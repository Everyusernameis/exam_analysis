"""
Weightage calculator — aggregates question marks per topic per year.
Computes total_marks, question_count, and percentage for every (year, topic) pair.
"""

import logging
from typing import List, Dict
from sqlalchemy.orm import Session
from .. import models

log = logging.getLogger(__name__)

TOPIC_ORDER = ["APT", "ALGO", "OS", "DBMS", "CN", "COA", "TOC", "CD", "DM", "LA", "PROG", "SE"]


def compute_and_store_weights(year: int, db: Session, tagger=None) -> List[models.TopicWeight]:
    """
    Reads all questions for the given year from DB,
    aggregates marks per topic, stores in topic_weights table.
    """
    questions: List[models.Question] = (
        db.query(models.Question)
        .filter(models.Question.year == year)
        .all()
    )

    if not questions:
        log.warning(f"No questions found for year {year}")
        return []

    # Aggregate
    agg: Dict[str, Dict] = {}
    total_cse_marks = 0.0

    for q in questions:
        code = q.topic_code
        if code not in agg:
            agg[code] = {"total_marks": 0.0, "question_count": 0}
        agg[code]["total_marks"] += q.marks
        agg[code]["question_count"] += 1
        if q.section == "cse":
            total_cse_marks += q.marks

    if total_cse_marks == 0:
        total_cse_marks = 100.0  # prevent div-by-zero

    # Delete existing weights for this year
    db.query(models.TopicWeight).filter(models.TopicWeight.year == year).delete()

    results = []
    for code, data in agg.items():
        name = tagger.get_topic_name(code) if tagger else code
        pct = round(data["total_marks"] / total_cse_marks * 100, 2) if code != "APT" else 0.0
        tw = models.TopicWeight(
            year=year,
            topic_code=code,
            topic_name=name,
            total_marks=round(data["total_marks"], 1),
            question_count=data["question_count"],
            percentage=pct,
        )
        db.add(tw)
        results.append(tw)

    db.commit()
    log.info(f"Stored {len(results)} topic weights for {year}")
    return results
