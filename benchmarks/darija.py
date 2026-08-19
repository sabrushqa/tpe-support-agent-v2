from __future__ import annotations

import argparse
import csv
import json
import random
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

from benchmarks.decision import throughput_summary
from benchmarks.metrics import latency_summary

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "darija_rephrase.jsonl"
ARABIC_RE = re.compile(r"[\u0600-\u06ff]")

PROMPTS = {
    "darija": (
        "Reformule fidèlement le message en darija marocaine naturelle, en alphabet arabe. "
        "Conserve exactement les codes, montants, références et noms techniques. "
        "N'ajoute aucun fait, diagnostic ni action. Réponds uniquement par la reformulation."
    ),
    "franco": (
        "Reformule fidèlement le message en darija marocaine écrite uniquement en alphabet latin "
        "et chiffres (franco-arabe). N'utilise aucune lettre arabe. Conserve exactement les codes, "
        "montants, références et noms techniques. N'ajoute aucun fait, diagnostic ni action. "
        "Réponds uniquement par la reformulation."
    ),
}


def load_cases() -> list[dict]:
    return [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]


def evaluate_output(case: dict, target: str, output: str) -> dict:
    folded = output.casefold()
    missing = [term for term in case["required"] if term.casefold() not in folded]
    invented = [term for term in case["forbidden"] if term.casefold() in folded]
    has_arabic = bool(ARABIC_RE.search(output))
    script_ok = has_arabic if target == "darija" else not has_arabic
    return {
        "required_terms_preserved": not missing,
        "missing_required_terms": missing,
        "forbidden_markers_found": invented,
        "script_ok": script_ok,
        "empty": not bool(output.strip()),
    }


def run_model(model: str, repetitions: int, temperature: float, timeout: float) -> dict:
    rows = []
    with httpx.Client(base_url="http://127.0.0.1:11434", timeout=timeout) as client:
        for case in load_cases():
            for target, instruction in PROMPTS.items():
                for repetition in range(1, repetitions + 1):
                    started = time.perf_counter()
                    error = None
                    try:
                        response = client.post("/api/chat", json={
                            "model": model,
                            "messages": [
                                {"role": "system", "content": instruction},
                                {"role": "user", "content": case["source"]},
                            ],
                            "stream": False,
                            "options": {"temperature": temperature},
                        })
                        response.raise_for_status()
                        payload = response.json()
                        output = (payload.get("message", {}).get("content") or "").strip()
                        eval_count = int(payload.get("eval_count") or 0)
                        eval_duration = int(payload.get("eval_duration") or 0)
                        tps = eval_count / (eval_duration / 1_000_000_000) if eval_count and eval_duration else None
                    except Exception as exc:
                        output, eval_count, tps = "", 0, None
                        error = f"{type(exc).__name__}: {exc}"
                    rows.append({
                        "model": model, "case_id": case["id"], "target": target,
                        "repetition": repetition, "source": case["source"], "output": output,
                        **evaluate_output(case, target, output),
                        "generated_tokens": eval_count,
                        "tokens_per_second": round(tps, 2) if tps else None,
                        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                        "error": error,
                    })
        try:
            running = client.get("/api/ps").json().get("models", [])
            footprint = next(({
                "size_bytes": item.get("size"), "size_vram_bytes": item.get("size_vram"),
                "quantization_level": item.get("details", {}).get("quantization_level"),
            } for item in running if item.get("name") == model), None)
        except Exception:
            footprint = None
    count = max(1, len(rows))
    return {"model": model, "metrics": {
        "runs": len(rows),
        "required_terms_preservation_rate": round(sum(r["required_terms_preserved"] for r in rows) / count, 4),
        "script_compliance_rate": round(sum(r["script_ok"] for r in rows) / count, 4),
        "forbidden_marker_rate": round(sum(bool(r["forbidden_markers_found"]) for r in rows) / count, 4),
        "empty_or_error_rate": round(sum(bool(r["empty"] or r["error"]) for r in rows) / count, 4),
        "latency": latency_summary([r["latency_ms"] for r in rows]),
        "tokens_per_second": throughput_summary([r["tokens_per_second"] for r in rows if r["tokens_per_second"]]),
        "loaded_model_footprint": footprint,
        "failures_by_target": dict(Counter(
            r["target"] for r in rows
            if not r["required_terms_preserved"] or not r["script_ok"] or r["forbidden_markers_found"]
        )),
    }, "rows": rows}


def write_blind_rubric(report: dict, path: Path) -> None:
    samples = []
    rng = random.Random(20260817)
    for model in report["models"]:
        for row in model["rows"]:
            if row["repetition"] == 1:
                samples.append(row)
    rng.shuffle(samples)
    key = {}
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "sample_id", "case_id", "target", "source", "output",
            "fidelity_1_5", "naturalness_1_5", "meaning_changed_yes_no", "reviewer", "comments",
        ])
        writer.writeheader()
        for index, row in enumerate(samples, 1):
            sample_id = f"S{index:03d}"
            key[sample_id] = {"model": row["model"], "case_id": row["case_id"], "target": row["target"]}
            writer.writerow({
                "sample_id": sample_id, "case_id": row["case_id"],
                "target": row["target"], "source": row["source"], "output": row["output"],
            })
    path.with_suffix(".key.json").write_text(
        json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--repetitions", type=int, default=30)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "darija-latest.json")
    parser.add_argument("--rubric", type=Path, default=ROOT / "results" / "darija-human-rubric.csv")
    args = parser.parse_args()
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repetitions": args.repetitions, "temperature": args.temperature,
        "cases": len(load_cases()),
        "models": [run_model(model, args.repetitions, args.temperature, args.timeout) for model in args.models],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_blind_rubric(report, args.rubric)
    print(json.dumps({m["model"]: m["metrics"] for m in report["models"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
