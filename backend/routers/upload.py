"""
Upload router — POST /upload or POST /ingest-all
Handles PDF upload or auto-ingests PDFs from the data/pdfs directory.
"""

import shutil
import logging
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from ..database import get_db
from ..config import settings
from .. import models
from ..services.pdf_parser import parse_pdf
from ..services.topic_tagger import TopicTagger
from ..services.weightage import compute_and_store_weights
from ..services.predictor import run_predictions

router = APIRouter(prefix="/upload", tags=["Upload"])
log = logging.getLogger(__name__)

_tagger = TopicTagger(settings.topics_json)


def _process_pdf(pdf_path: Path, year: int, db: Session):
    """Full pipeline: parse → tag → store questions → compute weights."""
    paper = db.query(models.Paper).filter(models.Paper.year == year).first()
    if paper:
        paper.status = "processing"
        db.commit()
    else:
        paper = models.Paper(year=year, filename=pdf_path.name, status="processing")
        db.add(paper)
        db.commit()
        db.refresh(paper)

    try:
        # 1. Parse PDF
        questions_data = parse_pdf(pdf_path, year)
        if not questions_data:
            raise ValueError("No questions extracted from PDF")

        # 2. Delete old questions for this year
        db.query(models.Question).filter(models.Question.year == year).delete()

        # 3. Tag and store
        for q in questions_data:
            code, confidence = _tagger.tag(q["question_no"], q["raw_text"], q["section"])
            qobj = models.Question(
                year=q["year"],
                question_no=q["question_no"],
                section=q["section"],
                topic_code=code,
                marks=q["marks"],
                raw_text=q["raw_text"],
                confidence=confidence,
            )
            db.add(qobj)

        db.commit()

        # 4. Compute topic weights
        import fitz
        doc = fitz.open(str(pdf_path))
        total_pages = len(doc)
        doc.close()

        compute_and_store_weights(year, db, _tagger)

        # 5. Update paper record
        paper.status = "processed"
        paper.total_pages = total_pages
        paper.total_questions = len(questions_data)
        db.commit()

        log.info(f"Year {year} processed: {len(questions_data)} questions")

    except Exception as e:
        log.error(f"Error processing {year}: {e}")
        paper.status = "error"
        paper.error_msg = str(e)
        db.commit()
        raise


@router.post("/file")
async def upload_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a GATE PDF. Filename must be the year, e.g. '2025.pdf'."""
    stem = Path(file.filename).stem
    if not stem.isdigit() or not (2010 <= int(stem) <= 2030):
        raise HTTPException(400, "Filename must be a 4-digit year, e.g. '2025.pdf'")

    year = int(stem)
    dest = settings.pdf_dir / file.filename
    dest.parent.mkdir(parents=True, exist_ok=True)

    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Process in background so the response is fast
    background_tasks.add_task(_process_pdf_bg, dest, year)
    return {"message": f"Uploaded {file.filename}. Processing year {year} in background."}


def _process_pdf_bg(pdf_path: Path, year: int):
    """Run inside background task with its own DB session."""
    from ..database import SessionLocal
    db = SessionLocal()
    try:
        _process_pdf(pdf_path, year, db)
    finally:
        db.close()


@router.post("/ingest-all")
async def ingest_all_pdfs(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Auto-ingest all PDFs found in backend/data/pdfs/.
    Skips years already processed.
    """
    pdf_dir = settings.pdf_dir
    pdfs = sorted(pdf_dir.glob("*.pdf"))
    if not pdfs:
        raise HTTPException(404, f"No PDFs found in {pdf_dir}")

    queued = []
    for pdf in pdfs:
        stem = pdf.stem
        if not stem.isdigit():
            continue
        year = int(stem)
        existing = db.query(models.Paper).filter(
            models.Paper.year == year,
            models.Paper.status == "processed"
        ).first()
        if existing:
            log.info(f"Year {year} already processed, skipping")
            continue
        background_tasks.add_task(_process_pdf_bg, pdf, year)
        queued.append(year)

    if not queued:
        return {"message": "All PDFs already processed.", "queued": []}

    return {"message": f"Queued {len(queued)} PDFs for processing.", "queued": queued}


@router.post("/predict")
async def trigger_prediction(
    target_year: int = 2027,
    db: Session = Depends(get_db),
):
    """Compute 2027 predictions from existing topic weights."""
    preds = run_predictions(db, target_year=target_year, tagger=_tagger)
    if not preds:
        raise HTTPException(400, "No topic weight data found. Run /upload/ingest-all first.")
    return {"message": f"Generated {len(preds)} predictions for {target_year}"}
