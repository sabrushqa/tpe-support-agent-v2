from __future__ import annotations

import argparse
import base64
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from benchmarks.decision import throughput_summary
from benchmarks.metrics import binary_classification, latency_summary

ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "data" / "vision_public.jsonl"
PROMPT = """Classify the IMAGE SOURCE, not merely visible words.
Reply PHOTO_TPE only for a camera photo showing the physical body of a dedicated payment terminal/card reader. Its casing, keypad, card slot, or terminal shape must be visible.
Reply SCREENSHOT for a browser, portal, application UI, document, slide, or phone/computer screenshot, even if it contains the words TPE or payment.
Reply NO for animals, people, identity documents, scenery and ordinary objects. When uncertain reply NO.
Reply with exactly one token: PHOTO_TPE, SCREENSHOT, or NO."""


def cases(manifest: Path = DEFAULT_DATA) -> list[dict]:
    return [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(model: str, repetitions: int, timeout: float, manifest: Path = DEFAULT_DATA) -> dict:
    rows = []
    with httpx.Client(base_url="http://127.0.0.1:11434", timeout=timeout) as client:
        for case in cases(manifest):
            image = base64.b64encode((manifest.parent / case["path"]).read_bytes()).decode()
            for repetition in range(1, repetitions + 1):
                started = time.perf_counter()
                error = None
                try:
                    response = client.post("/api/generate", json={
                        "model": model, "prompt": PROMPT, "images": [image],
                        "stream": False, "options": {"temperature": 0},
                    })
                    response.raise_for_status()
                    payload = response.json()
                    answer = (payload.get("response") or "").strip().upper()
                    eval_count = int(payload.get("eval_count") or 0)
                    eval_duration = int(payload.get("eval_duration") or 0)
                    tps = eval_count / (eval_duration / 1_000_000_000) if eval_count and eval_duration else None
                except Exception as exc:
                    answer, tps = "", None
                    error = f"{type(exc).__name__}: {exc}"
                predicted = answer == "PHOTO_TPE"
                rows.append({**case, "model": model, "repetition": repetition,
                    "answer": answer, "predicted_tpe": predicted,
                    "correct": predicted == case["is_physical_tpe"],
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                    "tokens_per_second": round(tps, 2) if tps else None, "error": error})
        try:
            running = client.get("/api/ps").json().get("models", [])
            footprint = next(({"size_bytes": m.get("size"), "size_vram_bytes": m.get("size_vram")}
                              for m in running if m.get("name") == model), None)
        except Exception:
            footprint = None
    binary = binary_classification(rows, "is_physical_tpe", "predicted_tpe")
    binary["false_accept_rate"] = round(binary["fp"] / max(1, binary["fp"] + binary["tn"]), 4)
    binary["false_reject_rate"] = round(binary["fn"] / max(1, binary["fn"] + binary["tp"]), 4)
    binary["latency"] = latency_summary([r["latency_ms"] for r in rows])
    binary["tokens_per_second"] = throughput_summary([r["tokens_per_second"] for r in rows if r["tokens_per_second"]])
    binary["error_rate"] = round(sum(r["error"] is not None for r in rows) / max(1, len(rows)), 4)
    binary["loaded_model_footprint"] = footprint
    return {"model": model, "metrics": binary, "rows": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=["llava:7b", "gemma3:4b"])
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "vision-compare.json")
    args = parser.parse_args()
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "repetitions": args.repetitions,
              "manifest": str(args.manifest), "images": len(cases(args.manifest)),
              "models": [run(m, args.repetitions, args.timeout, args.manifest) for m in args.models]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({m["model"]: m["metrics"] for m in report["models"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
