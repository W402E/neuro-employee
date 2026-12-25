# -*- coding: utf-8 -*-
r"""Малый замер шума на 39 вырезах photo_06.

Чистые вырезы и чистый замер берутся из сохранённой серии
`summary_consensus_qwen_context.json` (P1, контекст листка). На те же
вырезы накладываются два шума: гауссов (sigma=20) и «соль-перец» (3%).
Модель — та же `qwen2.5vl:3b`; промпт и контекст — из чистого замера.
Сырые ответы, вырезы и сводки остаются в `tests/corpus_local/` (вне git).
В stdout и отчёт идут только идентификаторы, счётчики и время.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import vision                         # noqa: E402
from tools import vision_crops as crops  # noqa: E402

SOURCE = (ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21" /
          "summary_consensus_qwen_context.json")
REFERENCE = (ROOT / "tests" / "corpus_local" / "vision-reference-done" /
             "vision-reference-done-photo_06.json")
PHOTO = ROOT / "tests" / "corpus_local" / "Photos-1-001" / "IMG_20261104_192209.jpg"
OUT = ROOT / "tests" / "corpus_local" / "vision-noise-2026-12-25"
BASE_SEED = 20261225
GAUSSIAN_SIGMA = 20.0
SALT_PEPPER = 0.03


def add_gaussian(image, sigma, seed):
    """Гауссов шум на RGB-картинке; seed фиксирует случайность."""
    array = np.asarray(image, dtype=np.float32)
    rng = np.random.default_rng(seed)
    noisy = array + rng.normal(0.0, sigma, array.shape)
    return Image.fromarray(np.clip(noisy, 0, 255).astype(np.uint8), "RGB")


def add_salt_pepper(image, fraction, seed):
    """3% пикселей: половина белых, половина чёрных."""
    array = np.asarray(image).copy()
    rng = np.random.default_rng(seed)
    roll = rng.random(array.shape[:2])
    array[roll < fraction / 2] = 255
    array[(roll >= fraction / 2) & (roll < fraction)] = 0
    return Image.fromarray(array, "RGB")


def _rows():
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    reference = Path(source.get("reference") or REFERENCE)
    if not reference.is_absolute():
        reference = ROOT / reference
    source["reference"] = str(reference)
    source["photo"] = source.get("photo") or str(PHOTO)
    rows = json.loads(reference.read_text(encoding="utf-8"))
    clean_dir = SOURCE.parent / ("crops_" + source["variant"])
    return source, rows, clean_dir


def _crop_list(rows, clean_dir):
    result = []
    for number, row in enumerate(rows, 1):
        if not row.get("rect"):
            continue
        path = clean_dir / ("row_%02d.png" % number)
        if not path.exists():
            continue
        with Image.open(path) as image:
            result.append({"row": number, "size": list(image.size)})
    return result


def _make_noisy(rows, clean_dir, variant, kind):
    target = OUT / ("crops_" + variant)
    target.mkdir(parents=True, exist_ok=True)
    for number, row in enumerate(rows, 1):
        if not row.get("rect"):
            continue
        source = clean_dir / ("row_%02d.png" % number)
        if not source.exists():
            continue
        with Image.open(source) as image:
            rgb = image.convert("RGB")
            if kind == "gaussian":
                noisy = add_gaussian(rgb, GAUSSIAN_SIGMA, BASE_SEED + number)
            else:
                noisy = add_salt_pepper(rgb, SALT_PEPPER, BASE_SEED + number)
        noisy.save(target / ("row_%02d.png" % number))


def main():
    source, rows, clean_dir = _rows()
    model = source["model"]
    os.environ["VISION_MODEL"] = model
    prompt = source["prompt"]
    context = source["context"]
    num_predict = source.get("num_predict")
    OUT.mkdir(parents=True, exist_ok=True)
    vision.clear_cache()
    vision._reset_state()
    warm = vision.warm_up()
    print("модель:", model, "; прогрев:", warm.get("status"), flush=True)
    items = [
        ("noise_gaussian_s20", "gaussian", {"sigma": GAUSSIAN_SIGMA}),
        ("noise_saltpepper_3pct", "saltpepper", {"fraction": SALT_PEPPER}),
    ]
    for variant, kind, params in items:
        _make_noisy(rows, clean_dir, variant, kind)
        crops_list = _crop_list(rows, clean_dir)
        records, unique = crops.measure(
            rows, crops_list, variant, False, prompt=prompt, context=context,
            num_predict=num_predict, out=OUT)
        data = crops.summary(records, unique)
        data.update({
            "variant": variant,
            "model": model,
            "margin": source.get("margin"),
            "reference": source.get("reference"),
            "photo": source.get("photo"),
            "prompt": prompt,
            "sheet_context": bool(context),
            "context": context or None,
            "context_warning": source.get("context_warning"),
            "num_predict": num_predict,
            "base_variant": source.get("variant"),
            "noise": kind,
            "noise_params": params,
            "noise_seed": BASE_SEED,
        })
        (OUT / ("summary_%s.json" % variant)).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(variant, json.dumps(data["vlm"]["rows"], ensure_ascii=False),
              json.dumps(data["vlm"]["unique"], ensure_ascii=False),
              "медиана:", round(data["vlm_median_seconds"] or 0, 2),
              "статусы:", data["vlm_statuses"], flush=True)
    subprocess.run(["ollama", "stop", model], capture_output=True,
                   text=True, timeout=60)
    print("модель выгружена:", model, flush=True)


if __name__ == "__main__":
    main()
