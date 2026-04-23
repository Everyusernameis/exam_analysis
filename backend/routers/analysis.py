"""
Analysis router — per-year topic breakdown.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.get("/{year}", response_model=schemas.YearAnalysis)
def get_year_analysis(year: int, db: Session = Depends(get_db)):
    paper = db.query(models.Paper).filter(models.Paper.year == year).first()
    if not paper:
        raise HTTPException(404, f"Year {year} not found. Upload the PDF first.")

    weights = (
        db.query(models.TopicWeight)
        .filter(models.TopicWeight.year == year)
        .all()
    )

    apt_marks = sum(w.total_marks for w in weights if w.topic_code == "APT")
    cse_marks = sum(w.total_marks for w in weights if w.topic_code != "APT")

    return schemas.YearAnalysis(
        year=year,
        total_marks=apt_marks + cse_marks,
        aptitude_marks=apt_marks,
        cse_marks=cse_marks,
        topic_weights=[schemas.TopicWeightOut.model_validate(w) for w in weights],
    )


@router.get("/{year}/questions", response_model=List[schemas.QuestionOut])
def get_year_questions(year: int, section: str = None, topic: str = None,
                       db: Session = Depends(get_db)):
    q = db.query(models.Question).filter(models.Question.year == year)
    if section:
        q = q.filter(models.Question.section == section)
    if topic:
        q = q.filter(models.Question.topic_code == topic.upper())
    questions = q.order_by(models.Question.question_no).all()
    if not questions:
        raise HTTPException(404, f"No questions for year {year}")
    return [schemas.QuestionOut.model_validate(q) for q in questions]
