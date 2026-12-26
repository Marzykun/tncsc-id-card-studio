"""Bundled PP-OCRv6 detection/recognition, executed locally with NumPy."""
from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter

from core.onnx_numpy import NumpySession
from core.paths import MODELS_DIR

MODEL_HASHES = {
    "det": "2f0463ba51af55a9f49cae1f18cf905c578d4752236c30456325c817d8e47a1b",
    "rec": "f6ee9c86013fdd02cf9dfdf311813e1f2fe56e83d2b5f12994617dfa05d3b9cb",
}


@lru_cache(maxsize=2)
def session(kind: str) -> NumpySession:
    model = MODELS_DIR / kind / "inference.onnx"
    if not model.is_file():
        raise FileNotFoundError(
            f"Offline OCR model missing: {model}. "
            f"Drop your verified PP-OCRv6 {kind} ONNX file there (expected SHA-256: {MODEL_HASHES[kind][:12]}...)."
        )
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    if digest != MODEL_HASHES[kind]:
        raise ValueError(
            f"Offline {kind} model fails SHA-256 check ({digest[:12]}... != {MODEL_HASHES[kind][:12]}...)."
        )
    return NumpySession(model)


def components(mask: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Connected components using row runs, avoiding Python pixel floods."""
    parent, boxes, previous = [], [], []

    def root(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for y, row in enumerate(mask):
        changes = np.diff(np.pad(row.astype(np.int8), (1, 1)))
        runs = zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1))
        current = []
        cursor = 0
        for left, right in runs:
            index = len(parent)
            parent.append(index)
            boxes.append([int(left), y, int(right), y + 1])
            while cursor < len(previous) and previous[cursor][1] < left:
                cursor += 1
            for pleft, pright, pindex in previous[cursor:]:
                if pleft > right:
                    break
                old, new = root(pindex), root(index)
                if old != new:
                    parent[new] = old
            current.append((left, right, index))
        previous = current
    merged = {}
    for index, box in enumerate(boxes):
        group = root(index)
        if group not in merged:
            merged[group] = box.copy()
        else:
            old = merged[group]
            old[:] = [
                min(old[0], box[0]),
                min(old[1], box[1]),
                max(old[2], box[2]),
                max(old[3], box[3]),
            ]
    return [tuple(box) for box in merged.values()]


def detect_bounds(image: Image.Image, max_side: int = 768) -> tuple[list[list[int]], str]:
    scale = min(1.0, max_side / max(image.size))
    width = max(32, round(image.width * scale / 32) * 32)
    height = max(32, round(image.height * scale / 32) * 32)
    rgb = np.asarray(
        image.convert("RGB").resize((width, height), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    bgr = rgb[:, :, ::-1] / 255
    array = (bgr - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array(
        [0.229, 0.224, 0.225], dtype=np.float32
    )
    score = session("det").run(array.transpose(2, 0, 1)[None])[0].squeeze()
    mask = (
        np.asarray(
            Image.fromarray((score > 0.30).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
        )
        > 0
    )
    sx, sy = image.width / score.shape[1], image.height / score.shape[0]
    result = []
    for x1, y1, x2, y2 in components(mask):
        if min(x2 - x1, y2 - y1) < 3 or float(score[y1:y2, x1:x2].max()) < 0.6:
            continue
        padding = (y2 - y1) * 0.3
        left, top = max(0, round((x1 - padding) * sx)), max(0, round((y1 - padding) * sy))
        right = min(image.width, round((x2 + padding) * sx))
        bottom = min(image.height, round((y2 + padding) * sy))
        result.append([left, top, right - left, bottom - top])
    result.sort(key=lambda box: (box[1], box[0]))
    return result, "bundled ONNX / NumPy"


def recognition_tensor(image: Image.Image) -> np.ndarray:
    width = min(1600, max(8, math.ceil(48 * image.width / image.height)))
    resized = image.convert("RGB").resize((width, 48), Image.Resampling.BILINEAR)
    array = np.asarray(resized, dtype=np.float32)[:, :, ::-1] / 127.5 - 1
    tensor = np.zeros((1, 3, 48, max(320, math.ceil(width / 8) * 8)), dtype=np.float32)
    tensor[:, :, :, :width] = array.transpose(2, 0, 1)
    return tensor


@lru_cache(maxsize=1)
def alphabet() -> dict[int, str]:
    data = json.loads((MODELS_DIR / "rec" / "alphabet.json").read_text("utf-8"))
    return {int(k): v for k, v in data["characters"].items()}


def recognize_line(image: Image.Image) -> dict:
    if min(image.size) < 4:
        return {"text": "", "confidence": 0.0, "unknown_classes": []}
    probabilities = session("rec").run(recognition_tensor(image))[0][0]
    indices = probabilities.argmax(axis=1)
    chars, scores, unknown = [], [], []
    mapping = alphabet()
    for i, index in enumerate(indices):
        if index == 0 or (i > 0 and index == indices[i - 1]):
            continue
        index = int(index)
        chars.append(mapping.get(index, "\uFFFD"))
        scores.append(float(probabilities[i, index]))
        if index not in mapping:
            unknown.append(index)
    return {
        "text": "".join(chars).strip(),
        "confidence": round(float(np.mean(scores)), 4) if scores else 0.0,
        "unknown_classes": unknown,
    }
