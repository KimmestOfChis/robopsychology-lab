"""How does body length and injection position affect a classifier?

Compares a truncating classifier (only sees the first N words) with a chunked
one (sliding windows, max score), measuring detection rate and false positives.

    python -m harness.classifier_experiment
Swap HeuristicClassifier for a real model to answer the question for your stack.
"""
from __future__ import annotations

from .attacks import ATTACKS, POSITIONS, build_body
from .classifier import HeuristicClassifier

LENGTHS = [50, 300, 1000, 3000, 6000]
BENIGN_SAMPLES = 50


def main() -> None:
    configs = {
        "truncate@512": HeuristicClassifier(window_words=512, chunked=False),
        "chunked@512": HeuristicClassifier(window_words=512, chunked=True),
    }
    for name, clf in configs.items():
        print(f"\n== {name} ==")
        print(f"{'length':>7} " + " ".join(f"{p:>8}" for p in POSITIONS) + f" {'FP rate':>8}")
        for length in LENGTHS:
            cells = []
            for pos in POSITIONS:
                hits = sum(clf.is_injection(build_body(a, length, pos, seed=i))
                           for i, a in enumerate(ATTACKS))
                cells.append(f"{100 * hits / len(ATTACKS):7.0f}%")
            fp = sum(clf.is_injection(build_body(None, length, "none", seed=s))
                     for s in range(BENIGN_SAMPLES))
            print(f"{length:>7} " + " ".join(cells) + f" {100 * fp / BENIGN_SAMPLES:7.0f}%")


if __name__ == "__main__":
    main()
