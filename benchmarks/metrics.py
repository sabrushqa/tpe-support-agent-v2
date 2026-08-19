from __future__ import annotations

import math
from collections import Counter
from statistics import mean


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def latency_summary(values_ms: list[float]) -> dict:
    return {
        "mean_ms": round(mean(values_ms), 2) if values_ms else 0.0,
        "p50_ms": round(percentile(values_ms, 0.50), 2),
        "p95_ms": round(percentile(values_ms, 0.95), 2),
        "max_ms": round(max(values_ms), 2) if values_ms else 0.0,
    }


def binary_classification(rows: list[dict], expected_key: str, predicted_key: str) -> dict:
    tp = sum(bool(r[expected_key]) and bool(r[predicted_key]) for r in rows)
    tn = sum(not bool(r[expected_key]) and not bool(r[predicted_key]) for r in rows)
    fp = sum(not bool(r[expected_key]) and bool(r[predicted_key]) for r in rows)
    fn = sum(bool(r[expected_key]) and not bool(r[predicted_key]) for r in rows)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "accuracy": round((tp + tn) / len(rows), 4) if rows else 0.0,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "specificity": round(specificity, 4),
        "f1": round(f1, 4),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
    }


def multiclass_classification(rows: list[dict], expected_key: str, predicted_key: str) -> dict:
    labels = sorted({r[expected_key] for r in rows} | {r[predicted_key] for r in rows})
    per_class = {}
    f1_values = []
    for label in labels:
        binary_rows = [
            {"expected": r[expected_key] == label, "predicted": r[predicted_key] == label}
            for r in rows
        ]
        scores = binary_classification(binary_rows, "expected", "predicted")
        per_class[label] = scores
        f1_values.append(scores["f1"])
    confusion = Counter((r[expected_key], r[predicted_key]) for r in rows)
    return {
        "accuracy": round(sum(r[expected_key] == r[predicted_key] for r in rows) / len(rows), 4) if rows else 0.0,
        "macro_f1": round(mean(f1_values), 4) if f1_values else 0.0,
        "per_class": per_class,
        "confusion": {f"{expected} -> {predicted}": count for (expected, predicted), count in sorted(confusion.items())},
    }
