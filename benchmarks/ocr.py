from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from agent.tools.vision_tool import _read_screen_code


def _distance(expected: str, actual: str) -> int:
    previous = list(range(len(actual) + 1))
    for i, left in enumerate(expected, 1):
        current = [i]
        for j, right in enumerate(actual, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (left != right)))
        previous = current
    return previous[-1]


def benchmark(manifest: Path) -> dict:
    rows = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip()]
    output = []
    tp = fp = fn = tn = edits = characters = 0
    latencies = []
    for row in rows:
        started = time.perf_counter()
        result = _read_screen_code((manifest.parent / row["path"]).read_bytes())
        latency = (time.perf_counter() - started) * 1000
        latencies.append(latency)
        expected = row.get("expected_code")
        candidates = result["code_candidates"]
        predicted = candidates[0] if len(candidates) == 1 else None
        if expected is None:
            if predicted is None: tn += 1
            else: fp += 1
        elif predicted == expected:
            tp += 1
        else:
            fn += 1
            if predicted is not None: fp += 1
        if expected is not None:
            edits += _distance(expected, predicted or "")
            characters += len(expected)
        output.append({**row, "prediction": result, "predicted_code": predicted,
                       "exact": predicted == expected, "latency_ms": round(latency, 2)})
    ordered = sorted(latencies)
    percentile = lambda q: ordered[min(len(ordered) - 1, round((len(ordered) - 1) * q))]
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    return {
        "samples": len(rows), "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "exact_match": sum(row["exact"] for row in output) / max(1, len(output)),
        "code_precision": precision, "code_recall": recall,
        "code_f1": 2 * precision * recall / max(1e-12, precision + recall),
        "cer": edits / max(1, characters),
        "false_code_rate": fp / max(1, fp + tn),
        "missed_code_rate": fn / max(1, tp + fn),
        "latency": {"p50_ms": round(percentile(.5), 2), "p95_ms": round(percentile(.95), 2)},
        "rows": output,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = benchmark(args.manifest)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
