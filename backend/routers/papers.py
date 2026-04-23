"""
Papers router — list and query processed papers.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/papers", tags=["Papers"])


@router.get("/", response_model=List[schemas.PaperOut])
def list_papers(db: Session = Depends(get_db)):
    papers = db.query(models.Paper).order_by(models.Paper.year).all()
    return [schemas.PaperOut.model_validate(p) for p in papers]


@router.get("/{year}", response_model=schemas.PaperOut)
def get_paper(year: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.year == year).first()
    if not paper:
        raise HTTPException(404, f"Paper for year {year} not found")
    return schemas.PaperOut.model_validate(paper)


@router.delete("/{year}")
def delete_paper(year: int, db: Session = Depends(get_db)):
    """Remove a paper and all its questions/weights from the DB."""
    paper = db.query(models.Paper).filter(models.Paper.year == year).first()
    if not paper:
        raise HTTPException(404, f"Paper {year} not found")
    db.query(models.Question).filter(models.Question.year == year).delete()
    db.query(models.TopicWeight).filter(models.TopicWeight.year == year).delete()
    db.delete(paper)
    db.commit()
    return {"message": f"Deleted paper {year} and all associated data"}
