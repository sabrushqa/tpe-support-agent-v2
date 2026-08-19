"""Evaluation reproductible des corpus réels audio et vision.

Les manifests sont volontairement externes aux exemples : aucune métrique
audio/vision n'est publiée tant que de vrais fichiers annotés ne sont pas
fournis.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold(), flags=re.UNICODE)


def _edit_distance(reference: list[str], hypothesis: list[str]) -> int:
    previous = list(range(len(hypothesis) + 1))
    for i, expected in enumerate(reference, 1):
        current = [i]
        for j, actual in enumerate(hypothesis, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (expected != actual)))
        previous = current
    return previous[-1]


def benchmark_audio(manifest: Path) -> dict:
    from agent.tools.audio_tool import transcribe_audio

    results = []
    total_edits = total_words = 0
    for row in _rows(manifest):
        media = (manifest.parent / row["path"]).resolve()
        if not media.is_file():
            raise FileNotFoundError(f"Fichier audio absent: {media}")
        prediction = transcribe_audio(str(media))
        ref, hyp = _tokens(row["transcript"]), _tokens(prediction["text"])
        edits = _edit_distance(ref, hyp)
        total_edits += edits
        total_words += len(ref)
        results.append({**row, "prediction": prediction, "word_edits": edits, "reference_words": len(ref)})
    return {"samples": len(results), "wer": total_edits / max(1, total_words), "rows": results}


def benchmark_vision(manifest: Path) -> dict:
    from agent.tools.vision_tool import analyze_photo

    results = []
    for row in _rows(manifest):
        media = (manifest.parent / row["path"]).resolve()
        if not media.is_file():
            raise FileNotFoundError(f"Image absente: {media}")
        prediction = analyze_photo(media.read_bytes())
        expected = bool(row["is_physical_tpe"])
        results.append({**row, "prediction": prediction, "correct": prediction["is_tpe"] == expected})
    false_accepts = sum(r["prediction"]["is_tpe"] and not r["is_physical_tpe"] for r in results)
    negatives = sum(not r["is_physical_tpe"] for r in results)
    return {
        "samples": len(results),
        "accuracy": sum(r["correct"] for r in results) / max(1, len(results)),
        "false_accept_rate": false_accepts / max(1, negatives),
        "rows": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["audio", "vision"])
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = benchmark_audio(args.manifest) if args.kind == "audio" else benchmark_vision(args.manifest)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
