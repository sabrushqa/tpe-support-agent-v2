from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import whisper

from benchmarks.media import _edit_distance, _tokens
from benchmarks.metrics import latency_summary

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "audio_synthetic.jsonl"
ARABIC_CHARS = re.compile(r"[\u0600-\u06ff]")


def cases() -> list[dict]:
    return [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]


def _chars(text: str) -> list[str]:
    return [char for char in text.casefold() if not char.isspace()]


def _rss_bytes() -> int:
    value = subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())], text=True)
    return int(value.strip()) * 1024


def run(model_name: str) -> dict:
    rss_before = _rss_bytes()
    load_started = time.perf_counter()
    model = whisper.load_model(model_name)
    load_ms = round((time.perf_counter() - load_started) * 1000, 2)
    rss_loaded = _rss_bytes()
    rows = []
    for case in cases():
        for condition in ("clean", "noisy"):
            path = DATA.parent / case[f"{condition}_path"]
            started = time.perf_counter()
            result = model.transcribe(str(path), language=case["language"], task="transcribe",
                                      fp16=False, temperature=0.0)
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            output = (result.get("text") or "").strip()
            reference_words, predicted_words = _tokens(case["transcript"]), _tokens(output)
            word_edits = _edit_distance(reference_words, predicted_words)
            reference_chars, predicted_chars = _chars(case["transcript"]), _chars(output)
            char_edits = _edit_distance(reference_chars, predicted_chars)
            codes_correct = all(code in output for code in case["codes"])
            rows.append({**case, "model": model_name, "condition": condition, "output": output,
                         "word_edits": word_edits, "reference_words": len(reference_words),
                         "char_edits": char_edits, "reference_chars": len(reference_chars),
                         "codes_correct": codes_correct, "latency_ms": latency_ms})
    total_words = sum(r["reference_words"] for r in rows)
    arabic = [r for r in rows if r["language"] == "ar"]
    coded = [r for r in rows if r["codes"]]
    metrics = {
        "samples": len(rows), "wer": round(sum(r["word_edits"] for r in rows) / max(1, total_words), 4),
        "cer_arabic": round(sum(r["char_edits"] for r in arabic) / max(1, sum(r["reference_chars"] for r in arabic)), 4),
        "code_accuracy": round(sum(r["codes_correct"] for r in coded) / max(1, len(coded)), 4),
        "wer_clean": round(sum(r["word_edits"] for r in rows if r["condition"] == "clean") /
                           max(1, sum(r["reference_words"] for r in rows if r["condition"] == "clean")), 4),
        "wer_noisy": round(sum(r["word_edits"] for r in rows if r["condition"] == "noisy") /
                           max(1, sum(r["reference_words"] for r in rows if r["condition"] == "noisy")), 4),
        "latency": latency_summary([r["latency_ms"] for r in rows]), "load_ms": load_ms,
        "rss_before_bytes": rss_before, "rss_loaded_bytes": rss_loaded,
        "model_rss_delta_bytes": max(0, rss_loaded - rss_before),
        "checkpoint_bytes": (Path.home() / ".cache" / "whisper" / f"{model_name}.pt").stat().st_size,
    }
    return {"model": model_name, "metrics": metrics, "rows": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=["base", "small"])
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "audio-compare.json")
    args = parser.parse_args()
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "dataset_type": "synthetic_tts",
              "models": [run(model) for model in args.models]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({m["model"]: m["metrics"] for m in report["models"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
