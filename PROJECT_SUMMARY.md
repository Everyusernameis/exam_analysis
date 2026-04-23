# GATE CSE Exam Paper Analysis System

> **An end-to-end pipeline for analyzing GATE Computer Science exam papers (2019–2026), extracting topic-wise weightage, and predicting trends for 2027 using weighted linear regression.**

---

## 📌 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [What We Built](#what-we-built)
  - [Backend (FastAPI + Python)](#backend-fastapi--python)
  - [Dashboard (HTML + CSS + JavaScript)](#dashboard-html--css--javascript)
  - [Data Pipeline](#data-pipeline)
- [Tech Stack](#tech-stack)
- [API Endpoints](#api-endpoints)
- [Database Schema](#database-schema)
- [How It Works](#how-it-works)
- [Future Improvements](#future-improvements)
- [Getting Started](#getting-started)

---

## Overview

This project was built to help GATE CSE aspirants understand **which topics carry the most weight** in the exam and **predict future trends**. We process 6 years of GATE CSE papers (2019, 2020, 2021, 2023, 2025, 2026), extract every question, tag it to one of 12 CSE topics using keyword matching, compute year-wise marks distribution, and forecast the 2027 exam using weighted linear regression.

---

## Architecture

```
┌──────────────┐      ┌─────────────────────┐      ┌──────────────────┐
│   PDF Files  │ ───► │   FastAPI Backend    │ ───► │  Dashboard (UI)  │
│  (6 papers)  │      │                     │      │  Chart.js + HTML │
└──────────────┘      │  ┌───────────────┐  │      └──────────────────┘
                      │  │  PDF Parser   │  │
                      │  │  (PyMuPDF)    │  │
                      │  └───────┬───────┘  │
                      │          ▼          │
                      │  ┌───────────────┐  │
                      │  │ Topic Tagger  │  │
                      │  │ (Keyword NLP) │  │
                      │  └───────┬───────┘  │
                      │          ▼          │
                      │  ┌───────────────┐  │
                      │  │  Weightage    │  │
                      │  │  Calculator   │  │
                      │  └───────┬───────┘  │
                      │          ▼          │
                      │  ┌───────────────┐  │
                      │  │  Predictor    │  │
                      │  │  (WLS Regr.)  │  │
                      │  └───────┬───────┘  │
                      │          ▼          │
                      │  ┌───────────────┐  │
                      │  │  SQLite DB    │  │
                      │  │  (gate.db)    │  │
                      │  └───────────────┘  │
                      └─────────────────────┘
```

---

## What We Built

### Backend (FastAPI + Python)

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI app entry point with CORS, lifespan, and router registration |
| `backend/config.py` | Centralized settings (DB URL, PDF directory, GATE exam structure) |
| `backend/database.py` | SQLAlchemy engine + session management (SQLite) |
| `backend/models.py` | 4 ORM models: `Paper`, `Question`, `TopicWeight`, `Prediction` |
| `backend/schemas.py` | Pydantic response schemas for API validation |
| `backend/requirements.txt` | Python dependencies (FastAPI, PyMuPDF, NumPy, SQLAlchemy, etc.) |

#### Services (Core Logic)

| File | Purpose |
|------|---------|
| `backend/services/pdf_parser.py` | Extracts questions from GATE PDFs using PyMuPDF. Handles multiple formats across years, detects question numbers (Q.1–Q.65), separates aptitude (Q1–10) from CSE (Q11–65), and auto-detects 1-mark vs 2-mark sections. |
| `backend/services/topic_tagger.py` | Tags each question to one of 12 GATE CSE topics using keyword matching with confidence scoring. Multi-word keywords are weighted higher. Uses `gate_topics.json` as the keyword dictionary. |
| `backend/services/weightage.py` | Aggregates question marks per topic per year, computes total marks, question count, and percentage contribution for each (year, topic) pair. |
| `backend/services/predictor.py` | Forecasts 2027 topic weightage using **weighted linear regression** (recent years weighted exponentially higher). Computes 90% confidence intervals and classifies trends as rising/falling/stable. |

#### Routers (API Endpoints)

| File | Purpose |
|------|---------|
| `backend/routers/upload.py` | PDF upload + bulk ingestion pipeline (`/upload/ingest-all`), triggers full processing pipeline |
| `backend/routers/analysis.py` | Year-wise analysis endpoint (`/analysis/{year}`) |
| `backend/routers/topics.py` | Topic trends, weightage, and comparison endpoints |
| `backend/routers/predict.py` | 2027 prediction endpoint (`/predict/2027`) |
| `backend/routers/papers.py` | List all processed papers with status |

#### Data Files

| File | Purpose |
|------|---------|
| `backend/data/gate_topics.json` | Master keyword dictionary with 12 GATE CSE topics, 400+ keywords, and color codes |
| `backend/data/gate.db` | SQLite database with all extracted questions, weightages, and predictions |
| `backend/data/pdfs/` | Storage for ingested GATE PDF papers |

### Dashboard (HTML + CSS + JavaScript)

| File | Purpose |
|------|---------|
| `dashboard/index.html` | Single-page dashboard with responsive layout, SVG logo, semantic HTML, and loading overlays |
| `dashboard/styles.css` | Premium dark-themed design with glassmorphism, animated backgrounds, custom scrollbar, gradient accents, and full mobile responsiveness (693 lines) |
| `dashboard/app.js` | Fetches data from the FastAPI backend and renders 6 interactive visualizations using Chart.js (684 lines) |

#### Dashboard Visualizations

1. **📊 Topic-wise Marks Distribution** — Bar chart showing marks per topic for a selected year (with year dropdown selector)
2. **📈 Topic Trends Across Years** — Line chart tracking how each topic's marks changed over 6 years
3. **🍩 Topic Distribution** — Doughnut chart showing percentage breakdown for the latest year
4. **🎯 2027 Predictions** — Bar chart with predicted marks + confidence intervals (color-coded by trend)
5. **🔮 2027 Prediction Details Table** — Detailed table with predicted marks, confidence range, trend badge, R² score, and visual bar
6. **🌡️ Year-over-Year Topic Heatmap** — Custom HTML heatmap comparing all topics across all years

#### Dashboard Features

- **Live API status indicator** with pulse animation
- **One-click PDF ingestion** with progress bar and loading overlay
- **Issues detection system** — Automatically flags missing years, extraction errors, low question counts, keyword-only tagging limitations, year gaps, and low R² predictions
- **Stats overview cards** — Papers processed, total questions, CSE topics, trending predictions
- **Paper processing status grid** — Visual cards showing each year's processing status
- **Responsive design** — Works on desktop, tablet, and mobile

### Utility Scripts

| File | Purpose |
|------|---------|
| `check_data.py` | Diagnostic script to verify data extraction quality — prints question counts, topic weights, missing questions, and anomalies per year |

---

## Tech Stack

| Category | Technology |
|----------|------------|
| **Backend Framework** | FastAPI 0.135.3 |
| **Server** | Uvicorn 0.44.0 |
| **Database** | SQLite via SQLAlchemy 2.0.49 |
| **PDF Parsing** | PyMuPDF (fitz) 1.27.2 |
| **Data Validation** | Pydantic 2.13.1 + Pydantic-Settings |
| **Numerical Computing** | NumPy 2.4.4 |
| **Data Analysis** | Pandas 3.0.2 |
| **Machine Learning** | scikit-learn 1.8.0, statsmodels 0.14.6 |
| **Frontend** | Vanilla HTML5 + CSS3 + JavaScript |
| **Charts** | Chart.js 4.4.7 + chartjs-plugin-datalabels |
| **Typography** | Inter + JetBrains Mono (Google Fonts) |

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Root — lists all available endpoints |
| `GET` | `/health` | Health check |
| `GET` | `/papers/` | List all processed papers with status |
| `POST` | `/upload/file` | Upload a single GATE PDF |
| `POST` | `/upload/ingest-all` | Auto-ingest all PDFs from `data/pdfs/` |
| `POST` | `/upload/predict` | Trigger 2027 prediction generation |
| `GET` | `/analysis/{year}` | Get year-wise topic analysis |
| `GET` | `/topics/weightage` | Get all topic weights across years |
| `GET` | `/topics/trends` | Get topic trend data for charts |
| `GET` | `/topics/compare?years=2021,2025,2026` | Compare specific years |
| `GET` | `/predict/2027` | Get 2027 predictions with confidence intervals |

---

## Database Schema

### Papers Table
Tracks each ingested PDF's processing status.
- `year`, `filename`, `total_pages`, `total_questions`, `status`, `error_msg`

### Questions Table
Stores every extracted question with its topic tag.
- `year`, `question_no`, `section` (aptitude/cse), `topic_code`, `marks` (1 or 2), `raw_text`, `confidence`

### Topic Weights Table
Aggregated marks per topic per year.
- `year`, `topic_code`, `topic_name`, `total_marks`, `question_count`, `percentage`

### Predictions Table
Forecasted 2027 values from weighted linear regression.
- `topic_code`, `topic_name`, `predicted_year`, `predicted_marks`, `predicted_percentage`, `lower_bound`, `upper_bound`, `trend`, `r_squared`

---

## How It Works

### 1. PDF Ingestion
- PDFs are placed in `backend/data/pdfs/` (named by year: `2019.pdf`, `2020.pdf`, etc.)
- The `/upload/ingest-all` endpoint triggers batch processing

### 2. Question Extraction
- PyMuPDF extracts raw text from every page
- Regex patterns identify question numbers (`Q.1` through `Q.65`)
- Text is cleaned: non-printable characters removed, page headers stripped, whitespace normalized
- Questions are split into aptitude (Q1–Q10) and CSE (Q11–Q65)
- Marks are auto-detected: 1-mark vs 2-mark based on section headers or GATE standard structure

### 3. Topic Tagging
- Each CSE question is scored against 12 topics using keyword matching
- Multi-word keywords receive higher weight (e.g., "binary search" > "search")
- The highest-scoring topic is assigned with a confidence score (0–1)
- Aptitude questions are always tagged as `APT`

### 4. Weightage Calculation
- For each (year, topic) pair: sum of marks, question count, percentage of total CSE marks
- Results stored in `topic_weights` table

### 5. Trend Prediction (2027)
- **Weighted Linear Regression**: Recent years weighted exponentially higher
- Predictions normalized so total CSE marks sum to 100
- **90% Confidence Intervals** using 1.65 × standard deviation of residuals
- **Trend Classification**: `rising` (slope > 0.3), `falling` (slope < -0.3), or `stable`
- **R² Score**: Measures goodness of fit for each topic's trend line

### 6. Dashboard Visualization
- Dashboard fetches all data from the API on load
- Charts rendered using Chart.js with interactive tooltips and animations
- Issues are auto-detected and surfaced prominently

---

## 🚀 Future Improvements

### High Priority

1. **🤖 ML-Based Topic Tagging**
   - Replace keyword matching with a trained NLP classifier (BERT/TF-IDF + SVM)
   - Use labeled training data from correctly-tagged questions to improve accuracy
   - Handle math-heavy and image-based questions that keyword matching misses

2. **🖼️ OCR Integration for Image-Based PDFs**
   - Some GATE papers (notably 2020) contain image-based questions
   - Integrate Tesseract OCR or Google Vision API for image text extraction
   - Pre-process images with contrast enhancement for better OCR accuracy

3. **📄 Missing Year Papers (2022, 2024)**
   - Add GATE 2022 and 2024 papers to eliminate data gaps
   - Gaps reduce prediction accuracy — filling them will improve R² scores

4. **🎯 Sub-Topic Level Analysis**
   - Break down broad topics (e.g., Algorithms) into sub-topics (e.g., Graph Algorithms, Dynamic Programming, Sorting)
   - Provide more granular study recommendations

### Medium Priority

5. **📊 Advanced Prediction Models**
   - Implement ARIMA or exponential smoothing for time-series forecasting
   - Ensemble multiple models and compare accuracy
   - Add cross-validation with leave-one-year-out strategy

6. **📱 Progressive Web App (PWA)**
   - Add service worker for offline access
   - Enable "Add to Home Screen" for mobile users
   - Cache API responses for instant loading

7. **🔐 User Authentication**
   - Add user accounts to save personalized analysis
   - Track study progress and topic mastery
   - Provide personalized study plans based on weak areas

8. **📤 Export & Sharing**
   - Export analysis as PDF/CSV reports
   - Generate shareable infographics for social media
   - Email scheduled weekly prediction updates

9. **🔗 Multi-Branch Support**
   - Extend to other GATE branches (ECE, EE, ME, etc.)
   - Provide cross-branch comparison where topics overlap

### Low Priority / Nice-to-Have

10. **🗣️ Natural Language Query**
    - "Which topic had the highest marks in 2025?"
    - "Show me the trend for OS over the last 5 years"
    - Implement using a simple NLU layer or LLM integration

11. **📈 Historical Accuracy Tracking**
    - Compare past predictions with actual exam results
    - Display prediction accuracy score on the dashboard
    - Build confidence over time as more data is added

12. **🎨 Theme Customization**
    - Light mode / dark mode toggle
    - Customizable color palette for accessibility
    - Print-friendly stylesheet

13. **🔔 Notification System**
    - Alert users when new papers are available
    - Notify when prediction models are updated
    - Exam date countdown with study reminders

14. **🧪 Automated Testing**
    - Unit tests for PDF parser, topic tagger, and predictor
    - Integration tests for API endpoints
    - End-to-end browser tests for the dashboard

15. **🐳 Containerization**
    - Dockerize the full application (backend + dashboard)
    - Add `docker-compose.yml` for one-command deployment
    - CI/CD pipeline with GitHub Actions

---

## Getting Started

### Prerequisites
- Python 3.10+
- pip

### Installation

```bash
# Clone the repository
git clone https://github.com/Everyusernameis/exam_analysis.git
cd exam_analysis

# Install dependencies
pip install -r backend/requirements.txt

# Place GATE PDFs in backend/data/pdfs/
# Files should be named: 2019.pdf, 2020.pdf, 2021.pdf, 2023.pdf, 2025.pdf, 2026.pdf

# Run the server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### Usage

1. Open `http://localhost:8000/docs` for the Swagger API documentation
2. Open `http://localhost:8000/dashboard/` for the visual dashboard
3. Click **"Ingest PDFs"** to process all papers
4. Explore the charts and predictions!

---

## Project Structure

```
exam paper anlysis/
├── backend/
│   ├── __init__.py
│   ├── main.py              # FastAPI application entry point
│   ├── config.py             # Application settings
│   ├── database.py           # SQLAlchemy setup
│   ├── models.py             # ORM models (Paper, Question, TopicWeight, Prediction)
│   ├── schemas.py            # Pydantic response schemas
│   ├── requirements.txt      # Python dependencies
│   ├── data/
│   │   ├── gate.db           # SQLite database
│   │   ├── gate_topics.json  # 12 topics with 400+ keywords
│   │   └── pdfs/             # GATE exam PDF papers
│   ├── routers/
│   │   ├── upload.py         # PDF upload & ingestion
│   │   ├── analysis.py       # Year-wise analysis
│   │   ├── topics.py         # Topic trends & weightage
│   │   ├── predict.py        # 2027 predictions
│   │   └── papers.py         # Paper listing
│   └── services/
│       ├── pdf_parser.py     # PDF text extraction & question splitting
│       ├── topic_tagger.py   # Keyword-based topic classification
│       ├── weightage.py      # Marks aggregation per topic per year
│       └── predictor.py      # Weighted linear regression forecasting
├── dashboard/
│   ├── index.html            # Dashboard UI
│   ├── styles.css            # Premium dark theme (693 lines)
│   └── app.js                # Chart.js visualizations (684 lines)
├── papers/                   # Original GATE PDF papers
├── check_data.py             # Data quality diagnostic script
└── PROJECT_SUMMARY.md        # This file
```

---

*Built with ❤️ for GATE CSE aspirants*
