"""
PDF Parser — extracts structured questions from GATE CS papers.

Handles multiple PDF formats seen across years:
  - 2019: "Q.1  <text>" style within General Aptitude Set sections
  - 2020: Response-sheet style (limited text — only options visible)
  - 2021, 2025, 2026: Full question text with Q.N numbering

Output: List[dict] with keys:
    question_no, section, marks, raw_text
"""

import re
import fitz  # PyMuPDF
import logging
from pathlib import Path
from typing import List, Dict, Optional

log = logging.getLogger(__name__)


# ── Marks detection helpers ───────────────────────────────────────────────────
_ONE_MARK_HDR  = re.compile(r"Q\s*\.\s*1\s*[-–—]\s*Q\s*\.\s*(\d+)\s+.*?one\s+mark", re.I)
_TWO_MARK_HDR  = re.compile(r"Q\s*\.\s*(\d+)\s*[-–—]\s*Q\s*\.\s*(\d+)\s+.*?two\s+mark", re.I)
_ONE_MARK_INLINE = re.compile(r"carry\s+ONE\s+mark", re.I)
_TWO_MARK_INLINE = re.compile(r"carry\s+TWO\s+mark", re.I)

# GA / Aptitude section header patterns
_GA_START = re.compile(r"General\s+Aptitude|GA\s*[-–]\s*General", re.I)
_CS_START = re.compile(r"Computer\s+Science|CS\s*[-–:]|CSE|Information\s+Technology", re.I)

# Question splitter — matches "Q.1", "Q. 1", "Q.No. 1", "Q.No.1"
_Q_SPLIT = re.compile(r"(?:Q\.No\.\s*|Q\.\s*)(\d+)\b")


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract full text from all pages using PyMuPDF."""
    doc = fitz.open(str(pdf_path))
    pages_text = []
    for page in doc:
        pages_text.append(page.get_text("text"))
    doc.close()
    return "\n".join(pages_text)


def detect_marks_map(full_text: str, total_q: int = 65) -> Dict[int, float]:
    """
    Returns a dict: {question_no -> marks (1.0 or 2.0)}
    Uses section headers like "Q1-Q5 ONE mark" or "Q26-Q55 TWO marks".
    Falls back to GATE standard: Q1-Q5=1m(apt), Q6-Q10=2m(apt), Q11-Q35=1m, Q36-Q65=2m
    """
    marks = {}
    # default GATE 2025+ structure
    for q in range(1, 6):    marks[q] = 1.0
    for q in range(6, 11):   marks[q] = 2.0
    for q in range(11, 36):  marks[q] = 1.0
    for q in range(36, 66):  marks[q] = 2.0

    # try to find explicit headers and override
    for m in re.finditer(r"Q\s*\.?\s*(\d+)\s*[-–—to]+\s*Q\s*\.?\s*(\d+)[^\n]*?(one|two)\s+mark", full_text, re.I):
        start_q, end_q, mark_type = int(m.group(1)), int(m.group(2)), m.group(3).lower()
        val = 1.0 if mark_type == "one" else 2.0
        for q in range(start_q, end_q + 1):
            marks[q] = val

    return marks


def split_into_questions(full_text: str) -> Dict[int, str]:
    """
    Split text into {question_no: raw_text} dict.
    Uses Q.N / Q.No.N pattern as delimiters.
    """
    segments: Dict[int, str] = {}
    matches = list(_Q_SPLIT.finditer(full_text))
    if not matches:
        return {}

    for i, match in enumerate(matches):
        q_no = int(match.group(1))
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
        text = full_text[start:end].strip()
        # deduplicate: keep longest text for a given question number
        if q_no not in segments or len(text) > len(segments[q_no]):
            segments[q_no] = text

    return segments


def clean_text(text: str) -> str:
    """Normalise whitespace and remove noise characters."""
    text = re.sub(r"[^\x20-\x7E\n]", " ", text)        # remove non-printable
    text = re.sub(r"\n{3,}", "\n\n", text)               # collapse blank lines
    text = re.sub(r"[ \t]{2,}", " ", text)               # collapse spaces
    text = re.sub(r"Page \d+ of \d+", "", text)          # remove page headers
    text = re.sub(r"GATE \d{4}.*?\n", "", text)          # remove doc headers
    text = re.sub(r"Copyright.*?\n", "", text, flags=re.I)
    return text.strip()


def is_aptitude_section(q_no: int) -> bool:
    return 1 <= q_no <= 10


def parse_pdf(pdf_path: Path, year: int) -> List[Dict]:
    """
    Main entry point.
    Returns list of dicts: {year, question_no, section, marks, raw_text}
    """
    log.info(f"Parsing {pdf_path.name} ...")
    raw = extract_text_from_pdf(pdf_path)
    cleaned = clean_text(raw)

    # Split into question segments
    q_map = split_into_questions(cleaned)
    marks_map = detect_marks_map(cleaned)

    if not q_map:
        log.warning(f"{year}: No questions found via regex — may be image-based PDF")
        return []

    results = []
    for q_no, text in sorted(q_map.items()):
        if q_no < 1 or q_no > 65:
            continue
        section = "aptitude" if is_aptitude_section(q_no) else "cse"
        marks = marks_map.get(q_no, 1.0 if q_no <= 35 else 2.0)
        results.append({
            "year": year,
            "question_no": q_no,
            "section": section,
            "marks": marks,
            "raw_text": text[:2000],   # cap at 2000 chars
        })

    log.info(f"{year}: Extracted {len(results)} questions")
    return results
