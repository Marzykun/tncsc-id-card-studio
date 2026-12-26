"""Offline scan preparation supporting multi-page PDF batch import."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps

DEFAULT_PHOTO = (0.004, 0.013, 0.16, 0.15)
DEFAULT_SIGNATURE = (0.53, 0.86, 0.31, 0.07)
MAX_PIXELS = 35_000_000


def load_scan_pages(data: bytes, filename: str) -> list[Image.Image]:
    """Load an image or multi-page PDF into a list of RGB PIL Images."""
    if not data or len(data) > 50 * 1024 * 1024:
        raise ValueError("Import a nonempty file smaller than 50 MB")
    if filename.lower().endswith(".pdf") or data.startswith(b"%PDF-"):
        pages: list[Image.Image] = []
        with pdfium.PdfDocument(data) as document:
            if len(document) == 0:
                raise ValueError("PDF has no pages")
            for idx in range(len(document)):
                page = document[idx]
                try:
                    width, height = page.get_size()
                    scale = 300 / 72
                    if width * height * scale * scale > MAX_PIXELS:
                        scale = max(1.0, (MAX_PIXELS / max(1.0, width * height)) ** 0.5)
                    bitmap = page.render(scale=scale)
                    try:
                        pages.append(bitmap.to_pil().convert("RGB").copy())
                    finally:
                        bitmap.close()
                finally:
                    page.close()
        return pages

    with Image.open(io.BytesIO(data)) as source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError("Scan exceeds the 35 MP limit")
        img = ImageOps.exif_transpose(source).convert("RGB")
    if min(img.size) < 300:
        raise ValueError("Scan resolution must be at least 300 px")
    return [img]


def deskew(image: Image.Image, limit: float = 7, step: float = 1.0) -> Image.Image:
    small = image.convert("L")
    small.thumbnail((700, 700), Image.Resampling.BILINEAR)
    scores = []
    angles = np.arange(-limit, limit + step / 2, step)
    for angle in angles:
        arr = np.asarray(small.rotate(float(angle), resample=Image.Resampling.BILINEAR, fillcolor=255))
        projection = (arr < 155).sum(axis=1).astype(np.float32)
        scores.append(float(np.square(np.diff(projection)).sum()))
    best = int(np.argmax(scores))
    zero = int(np.argmin(np.abs(angles)))
    if abs(angles[best]) < step or scores[best] < scores[zero] * 1.12:
        return image
    return image.rotate(float(angles[best]), resample=Image.Resampling.BICUBIC, expand=False, fillcolor="white")


def normalize_scan(image: Image.Image) -> Image.Image:
    normalized = ImageOps.autocontrast(image.convert("RGB"), cutoff=0.02, preserve_tone=True)
    return deskew(normalized, limit=4, step=1.0)


def crop_fraction(image: Image.Image, box) -> Image.Image:
    if len(box) != 4 or not all(np.isfinite(n) and 0 <= n <= 1 for n in box):
        raise ValueError("Crop must contain four fractions between 0 and 1")
    x, y, w, h = box
    left, top = round(x * image.width), round(y * image.height)
    right, bottom = round((x + w) * image.width), round((y + h) * image.height)
    return image.crop((left, top, min(right, image.width), min(bottom, image.height)))


def ink_mask(image: Image.Image, prefer_blue: bool = True) -> np.ndarray:
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    r, g, b = rgb.transpose(2, 0, 1)
    blue = (b - r > 14) & (b - g > 7) & (r < 220)
    if prefer_blue and np.count_nonzero(blue) >= 20:
        return blue
    gray = r * 0.299 + g * 0.587 + b * 0.114
    return gray < min(175.0, float(np.percentile(gray, 80)) - 28.0)


def prepare_handwriting(image: Image.Image) -> Image.Image:
    mask = ink_mask(image)
    ys, xs = np.nonzero(mask)
    if xs.size < 8:
        return image.convert("RGB")
    bounds = (max(0, int(xs.min()) - 4), max(0, int(ys.min()) - 4),
              min(image.width, int(xs.max()) + 5), min(image.height, int(ys.max()) + 5))
    gray = Image.fromarray(np.where(mask, 0, 255).astype(np.uint8)).crop(bounds).convert("RGB")
    return deskew(ImageOps.expand(gray, border=8, fill="white"), limit=12, step=2.0)


def detect_photo_crop(image: Image.Image) -> tuple[float, float, float, float]:
    small = image.copy()
    small.thumbnail((240, 340), Image.Resampling.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)
    h, w = arr.shape[:2]
    top = arr[: int(h * 0.36)]
    sat = top.max(axis=2) - top.min(axis=2)
    gray = top.mean(axis=2)
    score_map = (sat > 12).astype(np.float32) * 1.5 + (gray < 190).astype(np.float32)
    ww, wh = max(10, round(w * 0.165)), max(10, round(h * 0.155))
    if ww >= w or wh >= top.shape[0]:
        return DEFAULT_PHOTO
    cs = np.pad(score_map, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    sums = cs[wh:, ww:] - cs[:-wh, ww:] - cs[wh:, :-ww] + cs[:-wh, :-ww]
    best_y, best_x = np.unravel_index(np.argmax(sums), sums.shape)
    if float(sums[best_y, best_x]) / (ww * wh) < 0.20:
        return DEFAULT_PHOTO
    return (round(float(best_x) / w, 4), round(float(best_y) / h, 4),
            round(float(ww) / w, 4), round(float(wh) / h, 4))


def detect_signature_crop(image: Image.Image, label_box=None, south_layout: bool = False) -> tuple[float, float, float, float]:
    W, H = image.size
    rx1, ry1 = round(W * (0.50 if south_layout else 0.61)), round(H * (0.80 if south_layout else 0.76))
    rx2, ry2 = round(W * (0.92 if south_layout else 0.96)), round(H * (0.95 if south_layout else 0.94))
    sub = image.crop((rx1, ry1, rx2, ry2))
    mask = ink_mask(sub)
    ys, xs = np.nonzero(mask)
    if xs.size < 12:
        return DEFAULT_SIGNATURE
    x1 = max(0.0, (rx1 + max(0, int(xs.min()) - 6)) / W)
    y1 = max(0.0, (ry1 + max(0, int(ys.min()) - 5)) / H)
    x2 = min(1.0, (rx1 + min(sub.width, int(xs.max()) + 6)) / W)
    y2 = min(1.0, (ry1 + min(sub.height, int(ys.max()) + 5)) / H)
    return (round(x1, 4), round(y1, 4), round(max(0.06, x2 - x1), 4), round(max(0.03, y2 - y1), 4))


def save_photo(image: Image.Image, box, target: Path) -> None:
    photo = ImageOps.fit(crop_fraction(image, box), (600, 750), method=Image.Resampling.LANCZOS)
    target.parent.mkdir(parents=True, exist_ok=True)
    photo.save(target, format="PNG", dpi=(300, 300))


def save_signature(image: Image.Image, box, target: Path) -> None:
    crop = crop_fraction(image, box).convert("RGB")
    rgb = np.asarray(crop)
    mask = ink_mask(crop)
    result = Image.fromarray(np.dstack((rgb, mask.astype(np.uint8) * 255)))
    bounds = result.getbbox()
    if not bounds:
        raise ValueError("No signature ink detected in crop box")
    target.parent.mkdir(parents=True, exist_ok=True)
    result.crop(bounds).save(target, format="PNG", dpi=(300, 300))


def save_uploaded_media(data: bytes, kind: str, target: Path) -> None:
    with Image.open(io.BytesIO(data)) as source:
        img = ImageOps.exif_transpose(source)
        if kind == "photo":
            fitted = ImageOps.fit(img.convert("RGB"), (600, 750), method=Image.Resampling.LANCZOS)
            target.parent.mkdir(parents=True, exist_ok=True)
            fitted.save(target, format="PNG", dpi=(300, 300))
        else:
            save_signature(img.convert("RGB"), (0, 0, 1, 1), target)
