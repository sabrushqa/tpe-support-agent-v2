"""Génère un petit corpus OCR contrôlé ; aucune métrique réelle n'est prétendue."""
from __future__ import annotations

import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "ocr_synthetic"
MANIFEST = ROOT / "data" / "ocr_synthetic.jsonl"
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"


def _font(size: int):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def generate() -> list[dict]:
    random.seed(20260817)
    OUT.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    samples = []
    for code in ("04", "41", "43", "51", "97", "91", "9019"):
        samples.extend([(code, "clean"), (code, "dim"), (code, "blur")])
    samples.extend([(None, f"no_code_{index}") for index in range(1, 7)])

    for index, (code, variant) in enumerate(samples, 1):
        image = Image.new("RGB", (900, 1100), (225, 226, 222))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((170, 80, 730, 1020), radius=60, fill=(52, 55, 57))
        screen_color = (185, 215, 190) if variant != "dim" else (70, 82, 72)
        draw.rounded_rectangle((235, 165, 665, 440), radius=18, fill=screen_color)
        if code is None:
            text = random.choice(["INSEREZ CARTE", "BIENVENUE", "CONNEXION", "PATIENTEZ"])
        else:
            text = random.choice([f"ERREUR {code}", f"ERROR CODE {code}", f"CODE: {code}"])
        text_color = (15, 25, 17) if variant != "dim" else (170, 180, 170)
        box = draw.textbbox((0, 0), text, font=_font(48))
        draw.text(((900 - (box[2] - box[0])) / 2, 270), text, font=_font(48), fill=text_color)
        for row in range(4):
            for col in range(3):
                x, y = 280 + col * 135, 535 + row * 100
                draw.rounded_rectangle((x, y, x + 75, y + 62), radius=8, fill=(190, 190, 185))
                draw.text((x + 25, y + 8), str(row * 3 + col + 1), font=_font(28), fill=(25, 25, 25))
        if variant == "blur":
            image = image.filter(ImageFilter.GaussianBlur(radius=1.6))
        path = OUT / f"ocr_{index:02d}_{variant}.png"
        image.save(path)
        rows.append({
            "id": path.stem,
            "path": f"ocr_synthetic/{path.name}",
            "expected_code": code,
            "variant": variant,
            "dataset": "synthetic",
        })
    MANIFEST.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return rows


if __name__ == "__main__":
    print(json.dumps({"generated": len(generate()), "manifest": str(MANIFEST)}, ensure_ascii=False))
