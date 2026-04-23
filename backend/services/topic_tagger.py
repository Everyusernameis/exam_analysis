"""
Topic Tagger — assigns a GATE CS topic code to each question using keyword matching.

Strategy:
1. Lowercase the question text
2. Score each topic by counting keyword hits (longer keyword = higher weight)
3. Return the top-scoring topic code + a confidence score (0–1)
4. Aptitude questions always get APT code
"""

import json
import logging
import re
from pathlib import Path
from typing import Dict, Tuple

log = logging.getLogger(__name__)


class TopicTagger:
    def __init__(self, topics_json: Path):
        with open(topics_json, "r") as f:
            data = json.load(f)
        self.topics: Dict[str, dict] = data["topics"]

        # Pre-compile keyword → (topic_code, weight) lookup
        # Weight = len(keyword.split()) so multi-word keywords score higher
        self._kw_map: Dict[str, list] = {}  # keyword → [(code, weight)]
        for code, info in self.topics.items():
            for kw in info["keywords"]:
                kw_lower = kw.lower()
                weight = len(kw_lower.split()) + 1   # +1 base weight
                if kw_lower not in self._kw_map:
                    self._kw_map[kw_lower] = []
                self._kw_map[kw_lower].append((code, weight))

        # Sort keywords longest-first for greedy matching
        self._keywords_sorted = sorted(self._kw_map.keys(), key=lambda x: -len(x))

    def tag(self, question_no: int, text: str, section: str) -> Tuple[str, float]:
        """
        Returns (topic_code, confidence).
        Aptitude questions are always tagged APT.
        """
        if section == "aptitude":
            return "APT", 1.0

        if not text or len(text.strip()) < 5:
            return "ALGO", 0.1   # default fallback

        text_lower = text.lower()
        scores: Dict[str, float] = {code: 0.0 for code in self.topics}

        for kw in self._keywords_sorted:
            if kw in text_lower:
                for code, weight in self._kw_map[kw]:
                    scores[code] += weight

        # Remove APT from CSE questions
        scores.pop("APT", None)

        if not scores or max(scores.values()) == 0:
            return "ALGO", 0.1

        total = sum(scores.values())
        best_code = max(scores, key=lambda c: scores[c])
        confidence = round(scores[best_code] / total, 3) if total > 0 else 0.1

        return best_code, min(confidence, 1.0)

    def get_topic_name(self, code: str) -> str:
        return self.topics.get(code, {}).get("name", code)

    def get_topic_color(self, code: str) -> str:
        return self.topics.get(code, {}).get("color", "#888888")

    def all_topic_codes(self):
        return list(self.topics.keys())
