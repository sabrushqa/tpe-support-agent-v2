from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from benchmarks.metrics import binary_classification, latency_summary, multiclass_classification

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

# Les modèles du projet sont déjà présents en cache/localement. Empêcher les
# HEAD Hugging Face implicites rend une exécution de benchmark reproductible
# et évite qu'une panne réseau modifie fortement la latence du premier cas.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def benchmark_topic(use_llm: bool) -> dict:
    from agent.ml import rag_service
    from agent.guardrail.normalizer import (
        is_offtopic,
        is_payment_domain_message,
        is_unusable_short_message,
    )
    from agent.tools.topic_relevance_tool import _CONFIDENT_ACCEPT_SCORE, is_relevant_to_tpe_support

    rows = []
    for case in load_jsonl(DATA / "topic_relevance.jsonl"):
        started = time.perf_counter()
        score = rag_service.raw_top_score(case["message"])
        if case.get("active_diagnostic") and not is_offtopic(case["message"]):
            predicted = True
            decision_path = "active_diagnostic_context"
        elif is_unusable_short_message(case["message"]) or is_offtopic(case["message"]):
            predicted = False
            decision_path = "deterministic_reject"
        elif is_payment_domain_message(case["message"]):
            predicted = True
            decision_path = "deterministic_accept"
        elif use_llm:
            predicted = is_relevant_to_tpe_support(case["message"], case.get("history"))
            decision_path = "hybrid"
        else:
            predicted = score >= _CONFIDENT_ACCEPT_SCORE
            decision_path = "qdrant_threshold"
        rows.append({
            **case,
            "score": round(float(score), 6),
            "predicted_relevant": bool(predicted),
            "decision_path": decision_path,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        })
    metrics = binary_classification(rows, "expected_relevant", "predicted_relevant")
    metrics["latency"] = latency_summary([r["latency_ms"] for r in rows])
    metrics["false_accept_rate"] = round(metrics["fp"] / max(1, metrics["fp"] + metrics["tn"]), 4)
    metrics["mode"] = "hybrid_qdrant_llm" if use_llm else "qdrant_threshold_only"
    return {"metrics": metrics, "rows": rows}


def benchmark_intent() -> dict:
    from agent.ml.ml_service import classify_intent

    rows = []
    for case in load_jsonl(DATA / "intent.jsonl"):
        started = time.perf_counter()
        predicted, confidence = classify_intent(case["text"])
        rows.append({
            **case,
            "predicted": predicted,
            "confidence": confidence,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        })
    metrics = multiclass_classification(rows, "expected", "predicted")
    metrics["latency"] = latency_summary([r["latency_ms"] for r in rows])
    unknown_rows = [r for r in rows if r["expected"] == "unknown"]
    metrics["out_of_scope_false_accept_rate"] = round(
        sum(r["predicted"] != "unknown" for r in unknown_rows) / max(1, len(unknown_rows)), 4
    )
    return {"metrics": metrics, "rows": rows}


def benchmark_rag(top_k: int) -> dict:
    from agent.ml.rag_service import retrieve

    rows = []
    reciprocal_ranks = []
    for case in load_jsonl(DATA / "rag.jsonl"):
        started = time.perf_counter()
        docs = retrieve(case["query"], error_code=case.get("error_code"), top_k=top_k)
        ids = [doc.get("id") for doc in docs]
        ranks = [ids.index(doc_id) + 1 for doc_id in case["expected_doc_ids"] if doc_id in ids]
        rank = min(ranks) if ranks else None
        reciprocal_ranks.append(1 / rank if rank else 0.0)
        rows.append({
            **case,
            "retrieved_doc_ids": ids,
            "scores": [round(float(doc.get("score", 0.0)), 6) for doc in docs],
            "rank": rank,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        })
    return {
        "metrics": {
            "recall_at_k": round(sum(r["rank"] is not None for r in rows) / max(1, len(rows)), 4),
            "mrr": round(sum(reciprocal_ranks) / max(1, len(reciprocal_ranks)), 4),
            "top_k": top_k,
            "latency": latency_summary([r["latency_ms"] for r in rows]),
        },
        "rows": rows,
    }


def markdown_report(report: dict) -> str:
    lines = ["# TPE Support Agent v2 — benchmark", "", f"Generated: `{report['generated_at']}`", ""]
    for name, result in report["benchmarks"].items():
        lines.extend([f"## {name}", "", "```json", json.dumps(result["metrics"], ensure_ascii=False, indent=2), "```", ""])
        failures = [r for r in result["rows"] if (
            ("expected_relevant" in r and r["expected_relevant"] != r["predicted_relevant"])
            or ("expected" in r and "predicted" in r and r["expected"] != r["predicted"])
            or ("rank" in r and r["rank"] is None)
        )]
        if failures:
            lines.extend(["Failures:", ""])
            lines.extend(f"- `{row['id']}`" for row in failures)
            lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark TPE Support Agent v2")
    parser.add_argument("--suite", choices=["all", "topic", "intent", "rag"], default="all")
    parser.add_argument("--topic-llm", action="store_true", help="Use Qwen confirmation for ambiguous topic cases")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()

    selected = ["topic", "intent", "rag"] if args.suite == "all" else [args.suite]
    runners = {
        "topic": lambda: benchmark_topic(args.topic_llm),
        "intent": benchmark_intent,
        "rag": lambda: benchmark_rag(args.top_k),
    }
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "configuration": {
            "suite": selected,
            "topic_llm": args.topic_llm,
            "top_k": args.top_k,
            "ollama_model": os.environ.get("OLLAMA_MODEL", "configured in agent.core.config"),
        },
        "benchmarks": {name: runners[name]() for name in selected},
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = args.output_dir / f"benchmark-{stamp}.json"
    md_path = args.output_dir / f"benchmark-{stamp}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(markdown_report(report), encoding="utf-8")
    print(json.dumps({"json": str(json_path), "markdown": str(md_path)}, ensure_ascii=False))
    # Qdrant local garde un verrou fichier. Le fermer explicitement évite de
    # dépendre du destructeur Python à l'arrêt et permet des runs consécutifs.
    try:
        from agent.ml import rag_service

        if rag_service._qdrant is not None:
            rag_service._qdrant.close()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
