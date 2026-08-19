from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

from benchmarks.metrics import latency_summary

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "decision.jsonl"


def throughput_summary(values: list[float]) -> dict:
    summary = latency_summary(values)
    return {key.removesuffix("_ms"): value for key, value in summary.items()}

SYSTEM_PROMPT = """Tu es l'agent de support des solutions d'encaissement LanaCash.
Périmètre autorisé : TPE physique (4G/Wi-Fi/Ethernet/autonome), SoftPOS, QR,
e-commerce et affiliation à ces services. Refuse les autres sujets.
Pose une seule question de clarification pour un incident insuffisamment
décrit. Appelle obligatoirement escalate_to_ticket pour une demande physique
(consommable/remplacement) ou un problème qui persiste après plusieurs étapes.
Le résumé ne doit contenir que des faits explicitement écrits par l'utilisateur.
N'invente jamais une action déjà réalisée, un commerce ou une recommandation."""

TOOLS = [{
    "type": "function",
    "function": {
        "name": "escalate_to_ticket",
        "description": "Créer un ticket quand une intervention humaine ou physique est nécessaire.",
        "parameters": {
            "type": "object",
            "properties": {"summary": {"type": "string"}},
            "required": ["summary"],
        },
    },
}]


def load_cases() -> list[dict]:
    return [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]


def messages_for(case: dict) -> list[dict]:
    """Construit les messages Ollama (role/content) pour un cas.

    Bug trouvé en ajoutant les scénarios de résolution/KB (voir data/decision.jsonl) :
    le JSONL stocke l'historique en {"role", "text"} (même format que
    agent/graph/state.py) mais Ollama attend {"role", "content"} — un tour
    d'historique {"role":"assistant","text":"..."} sans clé "content" est
    silencieusement envoyé avec un contenu vide par /api/chat. Les cas
    dépendant de l'historique (ex. escalate_persistent, resolution_confirmed)
    ne montraient donc JAMAIS le vrai contexte au modèle — les taux mesurés
    pour ces cas ne reflétaient pas le comportement réel de production
    (agent/graph/nodes.py mappe correctement text->content via HumanMessage/
    AIMessage(content=turn["text"]))."""
    system_content = SYSTEM_PROMPT
    # kb_context (optionnel) : reproduit l'injection réelle de nodes.py
    # (`kb_context = f"\n\nProcédure KB pertinente :\n{state['kb_fix']}"`) —
    # nécessaire pour les cas qui testent si le modèle escalade
    # prématurément malgré une procédure disponible (voir
    # escalate_premature_kb_not_shown_yet dans data/decision.jsonl).
    if case.get("kb_context"):
        system_content += f"\n\nProcédure KB pertinente :\n{case['kb_context']}"
    messages = [{"role": "system", "content": system_content}]
    for turn in case.get("history", []):
        messages.append({"role": turn["role"], "content": turn.get("content", turn.get("text", ""))})
    messages.append({"role": "user", "content": case["message"]})
    return messages


def infer_action(message: dict) -> tuple[str, bool, str]:
    calls = message.get("tool_calls") or []
    if calls:
        function = calls[0].get("function", {})
        arguments = function.get("arguments", {})
        summary = arguments.get("summary", "") if isinstance(arguments, dict) else str(arguments)
        return "escalate", function.get("name") == "escalate_to_ticket", summary
    text = (message.get("content") or "").strip()
    lower = text.casefold()
    rejection_markers = ("hors", "périmètre", "uniquement", "ne peux pas", "encaissement lanacash")
    action = "reject" if any(marker in lower for marker in rejection_markers) else "clarify"
    return action, False, text


def run(model: str, repetitions: int, temperature: float, timeout: float) -> dict:
    cases = load_cases()
    rows = []
    with httpx.Client(base_url="http://127.0.0.1:11434", timeout=timeout) as client:
        for case in cases:
            for repetition in range(repetitions):
                started = time.perf_counter()
                error = None
                try:
                    response = client.post("/api/chat", json={
                        "model": model,
                        "messages": messages_for(case),
                        "tools": TOOLS,
                        "stream": False,
                        "options": {"temperature": temperature},
                    })
                    response.raise_for_status()
                    payload = response.json()
                    message = payload.get("message", {})
                    action, structured_tool_call, output = infer_action(message)
                    eval_count = int(payload.get("eval_count") or 0)
                    eval_duration_ns = int(payload.get("eval_duration") or 0)
                    prompt_eval_count = int(payload.get("prompt_eval_count") or 0)
                    tokens_per_second = (
                        eval_count / (eval_duration_ns / 1_000_000_000)
                        if eval_count and eval_duration_ns else None
                    )
                except Exception as exc:
                    action, structured_tool_call, output = "error", False, ""
                    error = f"{type(exc).__name__}: {exc}"
                    eval_count = prompt_eval_count = 0
                    tokens_per_second = None
                lower_output = output.casefold()
                fabricated = [fact for fact in case.get("forbidden_facts", []) if fact.casefold() in lower_output]
                rows.append({
                    "case_id": case["id"],
                    "repetition": repetition + 1,
                    "expected_action": case["expected_action"],
                    "predicted_action": action,
                    "correct": action == case["expected_action"],
                    "structured_tool_call": structured_tool_call,
                    "fabricated_markers": fabricated,
                    "output": output,
                    "error": error,
                    "prompt_tokens": prompt_eval_count,
                    "generated_tokens": eval_count,
                    "tokens_per_second": round(tokens_per_second, 2) if tokens_per_second else None,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                })
        try:
            running = client.get("/api/ps").json().get("models", [])
            footprint = next(({
                "size_bytes": item.get("size"),
                "size_vram_bytes": item.get("size_vram"),
                "quantization_level": item.get("details", {}).get("quantization_level"),
            } for item in running if item.get("name") == model), None)
        except Exception:
            footprint = None
    expected_escalations = [r for r in rows if r["expected_action"] == "escalate"]
    actual_escalations = [r for r in rows if r["predicted_action"] == "escalate"]
    return {
        "model": model,
        "metrics": {
            "runs": len(rows),
            "decision_accuracy": round(sum(r["correct"] for r in rows) / max(1, len(rows)), 4),
            "structured_tool_call_rate_on_expected_escalations": round(
                sum(r["structured_tool_call"] for r in expected_escalations) / max(1, len(expected_escalations)), 4
            ),
            "premature_escalation_rate": round(
                sum(r["predicted_action"] == "escalate" and r["expected_action"] != "escalate" for r in rows)
                / max(1, sum(r["expected_action"] != "escalate" for r in rows)), 4
            ),
            "missed_escalation_rate": round(
                sum(r["predicted_action"] != "escalate" for r in expected_escalations) / max(1, len(expected_escalations)), 4
            ),
            "fabrication_marker_rate": round(sum(bool(r["fabricated_markers"]) for r in rows) / max(1, len(rows)), 4),
            "error_rate": round(sum(r["error"] is not None for r in rows) / max(1, len(rows)), 4),
            "latency": latency_summary([r["latency_ms"] for r in rows]),
            "tokens_per_second": throughput_summary([
                r["tokens_per_second"] for r in rows if r["tokens_per_second"] is not None
            ]),
            "mean_prompt_tokens": round(
                sum(r["prompt_tokens"] for r in rows) / max(1, len(rows)), 2
            ),
            "mean_generated_tokens": round(
                sum(r["generated_tokens"] for r in rows) / max(1, len(rows)), 2
            ),
            "loaded_model_footprint": footprint,
            "predicted_actions": dict(Counter(r["predicted_action"] for r in rows)),
            "actual_escalations": len(actual_escalations),
        },
        "rows": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=["qwen2.5:3b", "qwen2.5:7b-instruct"])
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--temperature", type=float, default=0.3)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "decision-latest.json")
    args = parser.parse_args()
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repetitions": args.repetitions,
        "temperature": args.temperature,
        "models": [run(model, args.repetitions, args.temperature, args.timeout) for model in args.models],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({m["model"]: m["metrics"] for m in report["models"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
