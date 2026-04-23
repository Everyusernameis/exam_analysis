"""
Predict router — GET /predict/{year}
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from ..database import get_db
from .. import models, schemas
from ..services.predictor import run_predictions

router = APIRouter(prefix="/predict", tags=["Prediction"])


@router.get("/{year}", response_model=List[schemas.PredictionOut])
def get_predictions(year: int, db: Session = Depends(get_db)):
    """Get predictions for a target year. Auto-generates if not cached."""
    preds = (
        db.query(models.Prediction)
        .filter(models.Prediction.predicted_year == year)
        .order_by(models.Prediction.predicted_marks.desc())
        .all()
    )

    if not preds:
        # Auto-generate
        preds = run_predictions(db, target_year=year)
        if not preds:
            raise HTTPException(
                400,
                "No topic weight data available. Process PDFs via /upload/ingest-all first."
            )

    return [schemas.PredictionOut.model_validate(p) for p in preds]


@router.get("/{year}/summary")
def get_prediction_summary(year: int, db: Session = Depends(get_db)):
    """High-level prediction summary with trend annotations."""
    preds = db.query(models.Prediction).filter(
        models.Prediction.predicted_year == year
    ).order_by(models.Prediction.predicted_marks.desc()).all()

    if not preds:
        raise HTTPException(404, f"No predictions for {year}. Call GET /predict/{year} first.")

    rising   = [p.topic_code for p in preds if p.trend == "rising"]
    falling  = [p.topic_code for p in preds if p.trend == "falling"]
    stable   = [p.topic_code for p in preds if p.trend == "stable"]
    top3     = [(p.topic_code, p.predicted_marks) for p in preds[:3]]

    return {
        "year": year,
        "top_3_topics": top3,
        "rising_topics": rising,
        "falling_topics": falling,
        "stable_topics": stable,
        "total_predicted_marks": round(sum(p.predicted_marks for p in preds), 1),
    }
