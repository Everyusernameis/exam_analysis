from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# ── Paper ────────────────────────────────────────────────────────────────────
class PaperBase(BaseModel):
    year: int
    filename: str

class PaperOut(PaperBase):
    id: int
    total_pages: Optional[int]
    total_questions: Optional[int]
    status: str
    error_msg: Optional[str]
    created_at: Optional[datetime]

    model_config = {"from_attributes": True}


# ── Question ──────────────────────────────────────────────────────────────────
class QuestionOut(BaseModel):
    id: int
    year: int
    question_no: int
    section: str
    topic_code: str
    marks: float
    raw_text: Optional[str]
    confidence: float

    model_config = {"from_attributes": True}


# ── Topic Weight ──────────────────────────────────────────────────────────────
class TopicWeightOut(BaseModel):
    year: int
    topic_code: str
    topic_name: str
    total_marks: float
    question_count: int
    percentage: float

    model_config = {"from_attributes": True}


# ── Prediction ────────────────────────────────────────────────────────────────
class PredictionOut(BaseModel):
    topic_code: str
    topic_name: str
    predicted_year: int
    predicted_marks: float
    predicted_percentage: float
    lower_bound: float
    upper_bound: float
    trend: str
    r_squared: float

    model_config = {"from_attributes": True}


# ── Aggregate Responses ───────────────────────────────────────────────────────
class YearAnalysis(BaseModel):
    year: int
    total_marks: float
    aptitude_marks: float
    cse_marks: float
    topic_weights: List[TopicWeightOut]

class TrendData(BaseModel):
    topic_code: str
    topic_name: str
    color: str
    years: List[int]
    marks: List[float]
    percentages: List[float]

class DashboardSummary(BaseModel):
    years_processed: List[int]
    total_questions: int
    topics: List[str]
    latest_year: int
