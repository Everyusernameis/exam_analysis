"""
Topics router — cross-year trend data for all topics.
"""

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from ..database import get_db
from ..config import settings
from .. import models, schemas

router = APIRouter(prefix="/topics", tags=["Topics"])


@router.get("/weightage", response_model=List[schemas.TopicWeightOut])
def get_all_topic_weights(db: Session = Depends(get_db)):
    """All years × all topics weightage."""
    weights = db.query(models.TopicWeight).order_by(
        models.TopicWeight.year, models.TopicWeight.topic_code
    ).all()
    if not weights:
        raise HTTPException(404, "No data yet. Run /upload/ingest-all first.")
    return [schemas.TopicWeightOut.model_validate(w) for w in weights]


@router.get("/trends")
def get_topic_trends(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """
    Returns per-topic time series data suitable for line-chart rendering.
    Shape: [{topic_code, topic_name, color, years:[...], marks:[...], percentages:[...]}]
    """
    weights = db.query(models.TopicWeight).filter(
        models.TopicWeight.topic_code != "APT"
    ).order_by(models.TopicWeight.year).all()

    if not weights:
        raise HTTPException(404, "No data yet.")

    with open(settings.topics_json) as f:
        topics_meta = json.load(f)["topics"]

    # Group by topic
    grouped: Dict[str, Dict] = {}
    for w in weights:
        code = w.topic_code
        if code not in grouped:
            grouped[code] = {
                "topic_code": code,
                "topic_name": w.topic_name,
                "color": topics_meta.get(code, {}).get("color", "#888"),
                "years": [],
                "marks": [],
                "percentages": [],
            }
        grouped[code]["years"].append(w.year)
        grouped[code]["marks"].append(w.total_marks)
        grouped[code]["percentages"].append(w.percentage)

    return list(grouped.values())


@router.get("/compare")
def compare_topics(years: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Compare topic distribution across a comma-separated list of years.
    e.g. /topics/compare?years=2021,2025,2026
    """
    try:
        year_list = [int(y.strip()) for y in years.split(",")]
    except ValueError:
        raise HTTPException(400, "years must be comma-separated integers")

    weights = db.query(models.TopicWeight).filter(
        models.TopicWeight.year.in_(year_list),
        models.TopicWeight.topic_code != "APT"
    ).all()

    if not weights:
        raise HTTPException(404, "No data for requested years")

    # {topic_code: {year: marks}}
    result: Dict[str, Any] = {}
    for w in weights:
        if w.topic_code not in result:
            result[w.topic_code] = {"topic_name": w.topic_name, "by_year": {}}
        result[w.topic_code]["by_year"][w.year] = w.total_marks

    return {"years": year_list, "topics": result}
