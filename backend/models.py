from sqlalchemy import Column, Integer, String, Float, Text, DateTime, UniqueConstraint
from sqlalchemy.sql import func
from .database import Base


class Paper(Base):
    __tablename__ = "papers"

    id = Column(Integer, primary_key=True, index=True)
    year = Column(Integer, unique=True, index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    total_pages = Column(Integer)
    total_questions = Column(Integer)
    status = Column(String(50), default="processed")  # pending | processing | processed | error
    error_msg = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    year = Column(Integer, index=True, nullable=False)
    question_no = Column(Integer, nullable=False)
    section = Column(String(20), nullable=False)   # 'aptitude' | 'cse'
    topic_code = Column(String(10), index=True, nullable=False)
    marks = Column(Float, nullable=False)           # 1.0 or 2.0
    raw_text = Column(Text, nullable=True)
    confidence = Column(Float, default=1.0)         # topic tag confidence 0-1

    __table_args__ = (
        UniqueConstraint("year", "question_no", name="uq_year_qno"),
    )


class TopicWeight(Base):
    __tablename__ = "topic_weights"

    id = Column(Integer, primary_key=True, index=True)
    year = Column(Integer, index=True, nullable=False)
    topic_code = Column(String(10), index=True, nullable=False)
    topic_name = Column(String(100))
    total_marks = Column(Float, default=0.0)
    question_count = Column(Integer, default=0)
    percentage = Column(Float, default=0.0)         # % of total CSE marks

    __table_args__ = (
        UniqueConstraint("year", "topic_code", name="uq_year_topic"),
    )


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    topic_code = Column(String(10), index=True, nullable=False)
    topic_name = Column(String(100))
    predicted_year = Column(Integer, nullable=False)
    predicted_marks = Column(Float)
    predicted_percentage = Column(Float)
    lower_bound = Column(Float)
    upper_bound = Column(Float)
    trend = Column(String(20))   # 'rising' | 'falling' | 'stable'
    r_squared = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("topic_code", "predicted_year", name="uq_topic_year"),
    )
