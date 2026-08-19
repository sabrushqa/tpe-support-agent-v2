from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import Counter

import httpx

from benchmarks.metrics import latency_summary


async def one_request(client: httpx.AsyncClient, model: str, index: int) -> dict:
    started = time.perf_counter()
    try:
        response = await client.post("/api/generate", json={
            "model": model,
            "prompt": "Réponds en une phrase courte : le TPE ne se connecte plus au Wi-Fi.",
            "stream": False,
            "options": {"temperature": 0.0, "num_predict": 50},
        })
        response.raise_for_status()
        status = "ok"
    except Exception as exc:
        status = type(exc).__name__
    return {"index": index, "status": status, "latency_ms": (time.perf_counter() - started) * 1000}


async def run_level(model: str, concurrency: int, total: int, timeout: float) -> dict:
    semaphore = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(base_url="http://127.0.0.1:11434", timeout=timeout) as client:
        async def limited(index: int) -> dict:
            async with semaphore:
                return await one_request(client, model, index)
        started = time.perf_counter()
        rows = await asyncio.gather(*(limited(i) for i in range(total)))
    elapsed = time.perf_counter() - started
    return {
        "concurrency": concurrency,
        "total": total,
        "elapsed_s": round(elapsed, 3),
        "throughput_rps": round(total / elapsed, 3) if elapsed else 0.0,
        "error_rate": round(sum(r["status"] != "ok" for r in rows) / max(1, total), 4),
        "statuses": dict(Counter(r["status"] for r in rows)),
        "latency": latency_summary([r["latency_ms"] for r in rows]),
    }


async def main_async(args) -> int:
    report = {
        "model": args.model,
        "levels": [await run_level(args.model, level, args.total, args.timeout) for level in args.concurrency],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen2.5:7b-instruct")
    parser.add_argument("--concurrency", nargs="+", type=int, default=[1, 5, 10])
    parser.add_argument("--total", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())
