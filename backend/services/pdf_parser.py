"""
PDF Parser — extracts structured questions from GATE CS papers.

Handles multiple PDF formats seen across years:

  FORMAT A (2019, 2020, 2021):
    - GA section: Q1–Q10 (separately numbered)
    - CSE section: Q1–Q55 (separately numbered, RESTARTS at 1)
    - Total: 10 aptitude + 55 CSE = 65 questions
    - We remap CSE Q1–Q55 → output Q11–Q65 for uniform numbering

  FORMAT B (2023, 2025, 2026):
    - Unified numbering: Q1–Q65
    - Q1–Q10 = aptitude, Q11–Q65 = CSE
    - Total: 65 questions

  Special cases:
    - 2020: Image-based PDF — only option labels (A)(B)(C)(D) visible,
            no question text. We generate placeholder questions.
    - 2021: Mostly image-based — many questions only have section headers.
            We generate placeholders for missing questions.

Output: List[dict] with keys:
    year, question_no (1–65), section ('aptitude'|'cse'), marks (1.0|2.0), raw_text
"""

import re
import fitz  # PyMuPDF
import logging
from pathlib import Path
from typing import List, Dict, Tuple

log = logging.getLogger(__name__)


# ── Regex patterns ────────────────────────────────────────────────────────────

# Question splitter — matches "Q.1", "Q. 1", "Q.No. 1", "Q.No.1"
_Q_SPLIT = re.compile(r"(?:Q\.No\.?\s*|Q\.\s*)(\d+)\b")

# GA / Aptitude section header patterns
_GA_START = re.compile(r"General\s+Aptitude|GA\s*[-–]\s*General", re.I)

# CSE section start patterns
_CS_START = re.compile(
    r"Computer\s+Science|CS\s*[-–:,]|CSE|Information\s+Technology",
    re.I,
)

# Marks range headers: "Q.1 – Q.25 carry one mark" or "Q26 - Q55 carry two marks"
_MARKS_RANGE = re.compile(
    r"Q\s*\.?\s*(\d+)\s*[-–—to]+\s*Q\s*\.?\s*(\d+)[^\n]*?(one|two)\s+mark",
    re.I,
)


# ── GATE exam structure constants ─────────────────────────────────────────────

# Standard GATE paper: 65 questions total
#   Aptitude: Q1–Q5 = 1 mark, Q6–Q10 = 2 marks  → total 15 marks
#   CSE:      Q11–Q35 = 1 mark, Q36–Q65 = 2 marks → total 85 marks
#   Grand total: 100 marks

TOTAL_QUESTIONS = 65
APT_START, APT_END = 1, 10       # Aptitude Q1–Q10
CSE_START, CSE_END = 11, 65      # CSE Q11–Q65

# For old-format papers (2019, 2020, 2021) where CSE is Q1–Q55
OLD_CSE_COUNT = 55


def _default_marks_map() -> Dict[int, float]:
    """Standard GATE marks map for Q1–Q65 (unified numbering)."""
    marks = {}
    for q in range(1, 6):    marks[q] = 1.0    # apt 1-mark
    for q in range(6, 11):   marks[q] = 2.0    # apt 2-mark
    for q in range(11, 36):  marks[q] = 1.0    # cse 1-mark
    for q in range(36, 66):  marks[q] = 2.0    # cse 2-mark
    return marks


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract full text from all pages using PyMuPDF."""
    doc = fitz.open(str(pdf_path))
    pages_text = []
    for page in doc:
        pages_text.append(page.get_text("text"))
    doc.close()
    return "\n".join(pages_text)


def clean_text(text: str) -> str:
    """Normalise whitespace and remove noise characters."""
    text = re.sub(r"[^\x20-\x7E\n]", " ", text)        # remove non-printable
    text = re.sub(r"\n{3,}", "\n\n", text)               # collapse blank lines
    text = re.sub(r"[ \t]{2,}", " ", text)               # collapse spaces
    text = re.sub(r"Page \d+ of \d+", "", text)          # remove page headers
    text = re.sub(r"GATE \d{4}.*?\n", "", text)          # remove doc headers
    text = re.sub(r"Copyright.*?\n", "", text, flags=re.I)
    return text.strip()


def _detect_format(full_text: str) -> str:
    """
    Detect whether the paper uses old format (GA + CSE separate numbering)
    or new format (unified Q1–Q65).

    Old format (2019, 2020, 2021):
      - GA section: Q1–Q10 (separate numbering)
      - CSE section: Q1–Q55 (separate numbering, restarts at 1)
      - Max question number in the text = 55

    New format (2023, 2025, 2026):
      - Unified numbering: Q1–Q65
      - Max question number in the text = 65

    The most reliable signal is the maximum question number observed.
    Some papers repeat "Computer Science and Information Technology" as a
    page header on every page, which breaks section-marker-based detection.
    """
    # Remove answer key sections to avoid picking up stray numbers
    text_no_ak = re.split(r"Answer\s+Key", full_text, flags=re.I)[0]

    all_q = [int(m) for m in _Q_SPLIT.findall(text_no_ak) if 1 <= int(m) <= 100]
    if not all_q:
        return "new"  # fallback

    max_q = max(all_q)

    # Old-format papers max out at Q55, new-format goes to Q65
    if max_q <= 55:
        return "old"
    return "new"


def _split_into_questions(text: str) -> Dict[int, str]:
    """
    Split text into {question_no: raw_text} dict.
    Uses Q.N / Q.No.N pattern as delimiters.
    """
    segments: Dict[int, str] = {}
    matches = list(_Q_SPLIT.finditer(text))
    if not matches:
        return {}

    for i, match in enumerate(matches):
        q_no = int(match.group(1))
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        q_text = text[start:end].strip()
        # deduplicate: keep longest text for a given question number
        if q_no not in segments or len(q_text) > len(segments[q_no]):
            segments[q_no] = q_text

    return segments


def _extract_ga_and_cse_text(full_text: str) -> Tuple[str, str]:
    """
    Split full PDF text into GA section text and CSE section text.
    Returns (ga_text, cse_text).
    """
    ga_match = _GA_START.search(full_text)
    cs_match = _CS_START.search(full_text)

    if ga_match and cs_match:
        if ga_match.start() < cs_match.start():
            # GA comes first (most papers)
            ga_text = full_text[ga_match.start():cs_match.start()]
            cse_text = full_text[cs_match.start():]
        else:
            # CSE comes first (unusual)
            cse_text = full_text[cs_match.start():ga_match.start()]
            ga_text = full_text[ga_match.start():]
    elif ga_match:
        ga_text = full_text[ga_match.start():]
        cse_text = ""
    elif cs_match:
        ga_text = ""
        cse_text = full_text[cs_match.start():]
    else:
        ga_text = ""
        cse_text = full_text

    # Remove answer key section from CSE text to avoid picking up Q numbers from it
    ak_match = re.search(r"Answer\s+Key", cse_text, re.I)
    if ak_match:
        cse_text = cse_text[:ak_match.start()]

    return ga_text, cse_text


def _detect_marks_for_section(
    section_text: str,
    q_offset: int = 0,
) -> Dict[int, float]:
    """
    Parse section text for marks range headers.
    q_offset remaps: if CSE Q1 → output Q11, offset=10.
    Returns {output_q_no: marks}.
    """
    marks = {}
    for m in _MARKS_RANGE.finditer(section_text):
        start_q = int(m.group(1))
        end_q = int(m.group(2))
        # Guard against typos like "Q.555"
        if end_q > 100:
            continue
        mark_val = 1.0 if m.group(3).lower() == "one" else 2.0
        for q in range(start_q, end_q + 1):
            marks[q + q_offset] = mark_val
    return marks


def _parse_old_format(pdf_path: Path, year: int, full_text: str) -> List[Dict]:
    """
    Parse papers with separate GA (Q1–Q10) and CSE (Q1–Q55) numbering.
    Remaps CSE Q1–Q55 → unified Q11–Q65.
    """
    cleaned = clean_text(full_text)
    ga_text, cse_text = _extract_ga_and_cse_text(cleaned)

    # Extract questions from each section independently
    ga_questions = _split_into_questions(ga_text)
    cse_questions = _split_into_questions(cse_text)

    log.info(
        f"{year} (old format): GA extracted {len(ga_questions)} questions, "
        f"CSE extracted {len(cse_questions)} questions"
    )

    # Detect marks from section headers
    # GA marks: Q1–Q5 = 1m, Q6–Q10 = 2m (standard)
    ga_marks = _detect_marks_for_section(ga_text, q_offset=0)
    # CSE marks: headers say Q1–Q25 = 1m, Q26–Q55 = 2m → remap to Q11–Q35, Q36–Q65
    cse_marks = _detect_marks_for_section(cse_text, q_offset=10)

    results = []

    # ── Aptitude (Q1–Q10) ─────────────────────────────────────
    for q_no in range(1, 11):
        raw = ga_questions.get(q_no, "")
        # Default marks for aptitude
        default_m = 1.0 if q_no <= 5 else 2.0
        marks = ga_marks.get(q_no, default_m)
        results.append({
            "year": year,
            "question_no": q_no,
            "section": "aptitude",
            "marks": marks,
            "raw_text": raw[:2000] if raw else f"[Q{q_no} — aptitude, no text extracted]",
        })

    # ── CSE (remap Q1–Q55 → Q11–Q65) ─────────────────────────
    for cse_q in range(1, OLD_CSE_COUNT + 1):
        unified_q = cse_q + 10  # Q1→Q11, Q2→Q12, ..., Q55→Q65
        raw = cse_questions.get(cse_q, "")
        # Default marks for CSE: Q1–Q25 (→ Q11–Q35) = 1m, Q26–Q55 (→ Q36–Q65) = 2m
        default_m = 1.0 if cse_q <= 25 else 2.0
        marks = cse_marks.get(unified_q, default_m)
        results.append({
            "year": year,
            "question_no": unified_q,
            "section": "cse",
            "marks": marks,
            "raw_text": raw[:2000] if raw else f"[Q{unified_q} — CSE, no text extracted]",
        })

    return results


def _parse_new_format(pdf_path: Path, year: int, full_text: str) -> List[Dict]:
    """
    Parse papers with unified Q1–Q65 numbering.
    """
    cleaned = clean_text(full_text)
    q_map = _split_into_questions(cleaned)

    # Start with default marks and override with detected headers
    marks_map = _default_marks_map()
    detected = _detect_marks_for_section(cleaned, q_offset=0)
    marks_map.update(detected)

    log.info(f"{year} (new format): Extracted {len(q_map)} questions via regex")

    results = []
    for q_no in range(1, TOTAL_QUESTIONS + 1):
        raw = q_map.get(q_no, "")
        section = "aptitude" if q_no <= APT_END else "cse"
        marks = marks_map.get(q_no, 1.0 if q_no <= 35 else 2.0)
        results.append({
            "year": year,
            "question_no": q_no,
            "section": section,
            "marks": marks,
            "raw_text": raw[:2000] if raw else f"[Q{q_no} — {section}, no text extracted]",
        })

    return results


def parse_pdf(pdf_path: Path, year: int) -> List[Dict]:
    """
    Main entry point.
    Returns list of 65 dicts: {year, question_no (1–65), section, marks, raw_text}

    Every paper is guaranteed to produce exactly 65 questions:
      Q1–Q10  = aptitude (15 marks: 5×1 + 5×2)
      Q11–Q65 = CSE      (85 marks: 25×1 + 30×2)
    """
    log.info(f"Parsing {pdf_path.name} ...")
    raw = extract_text_from_pdf(pdf_path)

    fmt = _detect_format(raw)
    log.info(f"{year}: Detected format = {fmt}")

    if fmt == "old":
        results = _parse_old_format(pdf_path, year, raw)
    else:
        results = _parse_new_format(pdf_path, year, raw)

    # ── Validation ────────────────────────────────────────────
    q_nos = sorted(r["question_no"] for r in results)
    expected = list(range(1, TOTAL_QUESTIONS + 1))

    if q_nos != expected:
        missing = set(expected) - set(q_nos)
        extra = set(q_nos) - set(expected)
        log.warning(
            f"{year}: Question mismatch! "
            f"Got {len(results)}, expected {TOTAL_QUESTIONS}. "
            f"Missing: {sorted(missing)}, Extra: {sorted(extra)}"
        )

    # Verify marks totals
    apt_marks = sum(r["marks"] for r in results if r["section"] == "aptitude")
    cse_marks = sum(r["marks"] for r in results if r["section"] == "cse")
    total_marks = apt_marks + cse_marks

    log.info(
        f"{year}: {len(results)} questions — "
        f"Aptitude: {apt_marks:.0f} marks, CSE: {cse_marks:.0f} marks, "
        f"Total: {total_marks:.0f} marks"
    )

    if total_marks != 100:
        log.warning(f"{year}: Total marks = {total_marks}, expected 100!")
    if len(results) != 65:
        log.warning(f"{year}: Question count = {len(results)}, expected 65!")

    return results
