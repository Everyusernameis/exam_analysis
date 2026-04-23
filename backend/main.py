"""
GATE Exam Paper Analyser — FastAPI Application
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .database import init_db
from .config import settings
from .routers import upload, analysis, topics, predict, papers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create DB tables
    init_db()
    yield
    # Shutdown: nothing to do


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=(
        "Analyses GATE CS exam papers (2019-2026), extracts topic-wise weightage, "
        "and predicts 2027 marks distribution using trend analysis."
    ),
    lifespan=lifespan,
)

# Allow React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(papers.router)
app.include_router(upload.router)
app.include_router(analysis.router)
app.include_router(topics.router)
app.include_router(predict.router)


@app.get("/", tags=["Root"])
def root():
    return {
        "app": settings.app_name,
        "version": settings.version,
        "docs": "/docs",
        "endpoints": {
            "papers":    "GET  /papers",
            "ingest":    "POST /upload/ingest-all",
            "analysis":  "GET  /analysis/{year}",
            "trends":    "GET  /topics/trends",
            "weightage": "GET  /topics/weightage",
            "compare":   "GET  /topics/compare?years=2021,2025,2026",
            "predict":   "GET  /predict/2027",
        },
    }


@app.get("/health", tags=["Root"])
def health():
    return {"status": "ok"}


# Serve dashboard static files
dashboard_dir = Path(__file__).parent.parent / "dashboard"
if dashboard_dir.exists():
    app.mount("/dashboard", StaticFiles(directory=str(dashboard_dir), html=True), name="dashboard")

