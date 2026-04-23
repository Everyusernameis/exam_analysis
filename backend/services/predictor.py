"""
Predictor — forecasts 2027 GATE topic weightage using weighted linear regression.

For each topic:
  1. Collect (year, marks) pairs from topic_weights table
  2. Fit weighted linear regression (recent years get higher weight)
  3. Predict marks for target_year (default 2027)
  4. Compute 90% confidence interval using residuals
  5. Classify trend: rising / falling / stable

Results are stored in predictions table.
"""

import logging
import numpy as np
from typing import List, Dict
from sqlalchemy.orm import Session
from .. import models

log = logging.getLogger(__name__)


def _weighted_linreg(years: List[int], marks: List[float]):
    """
    Weighted least squares — more recent years weighted higher.
    Returns (slope, intercept, r_squared).
    """
    x = np.array(years, dtype=float)
    y = np.array(marks, dtype=float)
    n = len(x)

    # Exponential weights: w_i = exp( (i - n) / n ) so latest = ~1.0
    w = np.exp(np.arange(n, dtype=float) / n)
    w /= w.sum()

    x_mean = np.average(x, weights=w)
    y_mean = np.average(y, weights=w)

    cov = np.sum(w * (x - x_mean) * (y - y_mean))
    var = np.sum(w * (x - x_mean) ** 2)

    if var == 0:
        return 0.0, y_mean, 0.0

    slope = cov / var
    intercept = y_mean - slope * x_mean

    # R²
    y_pred = slope * x + intercept
    ss_res = np.sum(w * (y - y_pred) ** 2)
    ss_tot = np.sum(w * (y - y_mean) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0

    return slope, intercept, float(r2)


def run_predictions(
    db: Session,
    target_year: int = 2027,
    tagger=None,
) -> List[models.Prediction]:
    """
    Compute and store predictions for all CSE topics.
    """
    # Fetch all topic weights
    all_weights: List[models.TopicWeight] = (
        db.query(models.TopicWeight)
        .filter(models.TopicWeight.topic_code != "APT")
        .all()
    )

    if not all_weights:
        log.warning("No topic weights found — run analysis first")
        return []

    # Group by topic_code
    by_topic: Dict[str, Dict[int, float]] = {}
    topic_names: Dict[str, str] = {}
    for w in all_weights:
        if w.topic_code not in by_topic:
            by_topic[w.topic_code] = {}
            topic_names[w.topic_code] = w.topic_name
        by_topic[w.topic_code][w.year] = w.total_marks

    # Delete existing predictions for target_year
    db.query(models.Prediction).filter(
        models.Prediction.predicted_year == target_year
    ).delete()

    results = []
    predicted_marks_raw: Dict[str, float] = {}

    for code, year_marks in by_topic.items():
        years = sorted(year_marks.keys())
        marks = [year_marks[y] for y in years]

        if len(years) < 2:
            # Not enough data — use average
            pred = float(np.mean(marks))
            r2 = 0.0
            slope = 0.0
        else:
            slope, intercept, r2 = _weighted_linreg(years, marks)
            pred = slope * target_year + intercept

        # Ensure non-negative
        pred = max(0.0, pred)
        predicted_marks_raw[code] = pred

        # Confidence interval: ±1.65 * std of historical residuals (90% CI)
        if len(years) >= 2:
            years_arr = np.array(years, dtype=float)
            marks_arr = np.array(marks, dtype=float)
            slope_v, intercept_v, _ = _weighted_linreg(years, marks)
            residuals = marks_arr - (slope_v * years_arr + intercept_v)
            std_err = float(np.std(residuals)) if len(residuals) > 1 else float(np.mean(marks_arr) * 0.2)
            ci = 1.65 * std_err
        else:
            ci = pred * 0.3

        lower = max(0.0, pred - ci)
        upper = pred + ci

        # Trend classification
        if abs(slope) < 0.3:
            trend = "stable"
        elif slope > 0:
            trend = "rising"
        else:
            trend = "falling"

        results.append({
            "code": code,
            "name": topic_names.get(code, code),
            "pred": pred,
            "lower": lower,
            "upper": upper,
            "trend": trend,
            "r2": max(0.0, min(1.0, r2)),
        })

    # Normalise so CSE predictions sum ≈ 100 marks
    total_pred = sum(r["pred"] for r in results)
    scale = 100.0 / total_pred if total_pred > 0 else 1.0

    db_predictions = []
    for r in results:
        norm_marks = round(r["pred"] * scale, 2)
        norm_pct = round(norm_marks, 2)
        lower = round(max(0.0, r["lower"] * scale), 2)
        upper = round(r["upper"] * scale, 2)

        p = models.Prediction(
            topic_code=r["code"],
            topic_name=r["name"],
            predicted_year=target_year,
            predicted_marks=norm_marks,
            predicted_percentage=norm_pct,
            lower_bound=lower,
            upper_bound=upper,
            trend=r["trend"],
            r_squared=r["r2"],
        )
        db.add(p)
        db_predictions.append(p)

    db.commit()
    log.info(f"Stored {len(db_predictions)} predictions for {target_year}")
    return db_predictions
