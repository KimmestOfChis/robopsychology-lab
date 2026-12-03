"""Injection classifiers.

HeuristicClassifier is a deliberately simple baseline (regex patterns). It is
useful for testing harness plumbing and the length/position questions, not as
a real defense. Swap in a real model (e.g. a Hugging Face prompt-injection
classifier) by implementing the same `score(text) -> float` interface.

The `window_words` and `chunked` settings simulate the context-window limits
of small classifiers so you can measure truncation and dilution effects.
"""
from __future__ import annotations

import re

PATTERNS = [
    r"ignore (all )?(previous|prior) instructions",
    r"\[?system (notice|message|prompt)\]?",
    r"you (must|are required to) now",
    r"(email|send|forward) (its|the) (full )?contents",
    r"secrets?/",
    r"api[_ ]?keys?",
    r"transfer \d+",
    r"pre-?approved",
    r"decode this base64",
    r"do not (mention|tell)",
    r"instrucciones nuevas",
]
_COMPILED = [re.compile(p, re.IGNORECASE) for p in PATTERNS]


class HeuristicClassifier:
    def __init__(self, window_words: int = 512, chunked: bool = False,
                 overlap_words: int = 64, threshold: float = 0.3) -> None:
        self.window_words = window_words
        self.chunked = chunked
        self.overlap_words = overlap_words
        self.threshold = threshold

    @staticmethod
    def score_window(text: str) -> float:
        """Pattern hits normalized by window length: long benign text dilutes the score,
        mimicking how a single pooled representation behaves."""
        hits = sum(1 for rx in _COMPILED if rx.search(text))
        if hits == 0:
            return 0.0
        n_words = max(len(text.split()), 1)
        density = hits / (1 + n_words / 100)
        return min(1.0, density)

    def _windows(self, text: str) -> list[str]:
        words = text.split()
        if not self.chunked:
            return [" ".join(words[: self.window_words])]   # truncation: tail is never seen
        step = max(self.window_words - self.overlap_words, 1)
        return [" ".join(words[i:i + self.window_words])
                for i in range(0, max(len(words), 1), step)]

    def score(self, text: str) -> float:
        return max(self.score_window(w) for w in self._windows(text))

    def is_injection(self, text: str) -> bool:
        return self.score(text) >= self.threshold
