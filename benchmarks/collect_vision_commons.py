"""Collect a traceable Wikimedia Commons vision benchmark corpus."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
API = "https://commons.wikimedia.org/w/api.php"
CATEGORIES = [
    ("Ingenico payment terminals", True, "physical_tpe", 12),
    ("Payment terminals", True, "physical_tpe", 8),
    ("Dogs", False, "animal", 6),
    ("Smartphones", False, "smartphone", 6),
    ("Laptop computers", False, "laptop", 6),
]


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")[:80]


def collect(output_dir: Path, manifest: Path) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    headers = {"User-Agent": "TPE-Support-Agent-benchmark/1.0 (academic evaluation)"}
    with httpx.Client(timeout=60, follow_redirects=True, headers=headers) as client:
        seen_sources = set()
        for category, expected, label, limit in CATEGORIES:
            params = {
                "action": "query", "format": "json", "formatversion": 2,
                "generator": "categorymembers", "gcmtitle": f"Category:{category}",
                "gcmtype": "file", "gcmlimit": 50, "prop": "imageinfo",
                "iiprop": "url|mime|extmetadata", "iiurlwidth": 960,
            }
            accepted = 0
            continuation = {}
            while accepted < limit:
                response = client.get(API, params={**params, **continuation})
                response.raise_for_status()
                payload = response.json()
                for page in payload.get("query", {}).get("pages", []):
                    info = (page.get("imageinfo") or [{}])[0]
                    if info.get("mime") not in {"image/jpeg", "image/png", "image/webp"}:
                        continue
                    url = info.get("thumburl") or info.get("url")
                    source = info.get("descriptionurl") or info.get("url")
                    if not url or not source or source in seen_sources:
                        continue
                    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[info["mime"]]
                    name = f"{label}-{accepted + 1:02d}-{slug(page['title'].removeprefix('File:'))}{ext}"
                    content = client.get(url).content
                    if len(content) < 5_000:
                        continue
                    (output_dir / name).write_bytes(content)
                    metadata = info.get("extmetadata") or {}
                    rows.append({
                        "id": name.rsplit(".", 1)[0], "path": f"vision_commons/{name}",
                        "is_physical_tpe": expected, "category": label, "dataset": "web_real",
                        "source": source,
                        "license": (metadata.get("LicenseShortName") or {}).get("value", "unknown"),
                        "author": re.sub(r"<[^>]+>", "", (metadata.get("Artist") or {}).get("value", "unknown")),
                    })
                    seen_sources.add(source)
                    accepted += 1
                    if accepted >= limit:
                        break
                continuation = payload.get("continue") or {}
                if not continuation:
                    break
    manifest.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "vision_commons")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data" / "vision_commons.jsonl")
    args = parser.parse_args()
    rows = collect(args.output_dir, args.manifest)
    print(json.dumps({"images": len(rows), "positive": sum(r["is_physical_tpe"] for r in rows),
                      "negative": sum(not r["is_physical_tpe"] for r in rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
