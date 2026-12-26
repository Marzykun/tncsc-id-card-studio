"""Generate an OCR-optimized A4 printable & fillable TNCSC Employee Bio-Data Form PDF.

Geometry is intentionally aligned with core/cropper.py and core/extractor.py:
- Header & Region checkboxes sit inside y < 0.12 (ignored by OCR line filtering).
- Photo box sits in top-right (x=0.76..0.925, y=0.040..0.195), matching detect_photo_crop().
- Left-aligned anchor labels sit in x=0.08..0.28 (< 0.32), separated from write-in lines (x=0.34..0.92).
- Fields follow the standard North sequence (NAME -> ... -> ADDRESS -> PHONE -> SIGNATURE).
- Signature ink box sits in x=0.62..0.92, y=0.795..0.895 inside detect_signature_crop()'s search zone
  with no dark printed label inside the crop zone.
"""
from __future__ import annotations

from dataclasses import dataclass

# A4 portrait in PDF points (210 x 297 mm)
PAGE_W = 595.28
PAGE_H = 841.89


@dataclass(frozen=True)
class _FieldRow:
    key: str
    label: str
    hint: str
    y_frac: float
    lines: int = 1
    line_step: float = 0.043


_ROWS: tuple[_FieldRow, ...] = (
    _FieldRow("name", "NAME", "Block letters", 0.220),
    _FieldRow("ecpf_no", "ECPF NO", "e.g. 155770", 0.275),
    _FieldRow("designation", "DESIGNATION", "e.g. SUPDT / ASST", 0.330),
    _FieldRow("dob", "DATE OF BIRTH", "DD - MM - YYYY", 0.385),
    _FieldRow("blood_group", "BLOOD GROUP", "e.g. O+, A+, AB-", 0.440),
    _FieldRow("aadhaar_no", "AADHAAR NO", "12 digits", 0.495),
    _FieldRow(
        "address",
        "ADDRESS",
        "",
        0.555,
        lines=4,
        line_step=0.044,
    ),
    _FieldRow("phone", "PHONE", "", 0.742),
)


def _pdf_escape(text: str) -> str:
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )


def _y(frac: float) -> float:
    """Convert top-down normalized fraction (0=top, 1=bottom) to PDF bottom-up Y points."""
    return PAGE_H * (1.0 - frac)


def _x(frac: float) -> float:
    return PAGE_W * frac


def _text(ops: list[str], x_pt: float, y_pt: float, text: str, font: str = "F1", size: float = 10.0,
          rgb: tuple[float, float, float] = (0.07, 0.09, 0.15)) -> None:
    r, g, b = rgb
    ops.append(
        f"BT /{font} {size:.2f} Tf {r:.3f} {g:.3f} {b:.3f} rg "
        f"1 0 0 1 {x_pt:.2f} {y_pt:.2f} Tm ({_pdf_escape(text)}) Tj ET"
    )


def _line(ops: list[str], x1: float, y1: float, x2: float, y2: float,
          width: float = 0.7, rgb: tuple[float, float, float] = (0.78, 0.82, 0.87),
          dash: str = "") -> None:
    r, g, b = rgb
    ops.append("q")
    ops.append(f"{width:.2f} w {r:.3f} {g:.3f} {b:.3f} RG")
    if dash:
        ops.append(f"[{dash}] 0 d")
    ops.append(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")
    ops.append("Q")


def _rect(ops: list[str], x: float, y: float, w: float, h: float,
          width: float = 0.8, stroke_rgb: tuple[float, float, float] = (0.75, 0.80, 0.86),
          fill_rgb: tuple[float, float, float] | None = None, dash: str = "") -> None:
    ops.append("q")
    ops.append(f"{width:.2f} w {stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG")
    if fill_rgb is not None:
        ops.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg")
    if dash:
        ops.append(f"[{dash}] 0 d")
    ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {'B' if fill_rgb is not None else 'S'}")
    ops.append("Q")


def build_biodata_pdf() -> bytes:
    """Build a single-page A4 printable & fillable PDF bio-data form."""
    ops: list[str] = []

    # Subtle outer header accent bar at very top
    _rect(ops, 0, PAGE_H - 10.0, PAGE_W, 10.0, width=0.0, stroke_rgb=(0.10, 0.14, 0.49), fill_rgb=(0.10, 0.14, 0.49))

    # Header block (y < 0.12 so OCR skips printed header text)
    _text(ops, _x(0.08), _y(0.048), "TAMIL NADU CIVIL SUPPLIES CORPORATION", font="F2", size=13.5, rgb=(0.06, 0.09, 0.16))
    _text(ops, _x(0.08), _y(0.072), "ID CARD EMPLOYEE BIO-DATA FORM", font="F2", size=11.0, rgb=(0.10, 0.14, 0.49))
    _text(ops, _x(0.08), _y(0.097), "Region:", font="F2", size=9.0, rgb=(0.28, 0.33, 0.41))
    _rect(ops, _x(0.165), _y(0.100), 9.0, 9.0, width=0.8, stroke_rgb=(0.35, 0.42, 0.52))
    _text(ops, _x(0.190), _y(0.097), "Chennai - North", font="F1", size=9.0, rgb=(0.28, 0.33, 0.41))
    _rect(ops, _x(0.355), _y(0.100), 9.0, 9.0, width=0.8, stroke_rgb=(0.35, 0.42, 0.52))
    _text(ops, _x(0.380), _y(0.097), "Chennai - South", font="F1", size=9.0, rgb=(0.28, 0.33, 0.41))

    _line(ops, _x(0.08), _y(0.114), _x(0.73), _y(0.114), width=0.8, rgb=(0.82, 0.85, 0.90))

    # Top-right Passport Photo Box (0.165w x 0.155h inside y < 0.36)
    px, py_top = _x(0.76), _y(0.040)
    pw, ph = _x(0.165), PAGE_H * 0.155
    _rect(ops, px, py_top - ph, pw, ph, width=0.9, stroke_rgb=(0.68, 0.73, 0.80), dash="4 3")
    _text(ops, px + 11.0, py_top - ph * 0.42, "AFFIX PASSPORT", font="F2", size=7.5, rgb=(0.58, 0.64, 0.72))
    _text(ops, px + 18.0, py_top - ph * 0.55, "SIZE PHOTO", font="F2", size=7.5, rgb=(0.58, 0.64, 0.72))
    _text(ops, px + 19.0, py_top - ph * 0.68, "(35 x 45 mm)", font="F1", size=7.0, rgb=(0.64, 0.70, 0.78))

    # Field rows + AcroForm widget definitions
    widgets: list[dict] = []
    val_x = _x(0.34)
    val_w = _x(0.92) - val_x

    for row in _ROWS:
        y_top = _y(row.y_frac)
        _text(ops, _x(0.08), y_top, row.label, font="F2", size=10.0, rgb=(0.07, 0.09, 0.15))
        _text(ops, _x(0.305), y_top, ":", font="F2", size=10.0, rgb=(0.28, 0.33, 0.41))

        if row.hint:
            for idx, hint_ln in enumerate(row.hint.split("\n")):
                _text(ops, _x(0.08), y_top - 12.0 - idx * 10.5, hint_ln, font="F1", size=7.0, rgb=(0.52, 0.57, 0.65))

        for line_idx in range(row.lines):
            ly = _y(row.y_frac + line_idx * row.line_step)
            _line(ops, val_x, ly - 3.0, _x(0.92), ly - 3.0, width=0.75, rgb=(0.78, 0.82, 0.87))
            field_name = f"{row.key}_{line_idx + 1}" if row.lines > 1 else row.key
            widgets.append({
                "name": field_name,
                "rect": (val_x, ly - 2.0, _x(0.92), ly + 17.0),
                "multiline": False,
            })

    # Signature anchor on left + clean capture box on bottom right (x=0.62..0.92, y=0.795..0.895)
    _text(ops, _x(0.08), _y(0.835), "SIGNATURE", font="F2", size=10.0, rgb=(0.07, 0.09, 0.15))
    _text(ops, _x(0.305), _y(0.835), ":", font="F2", size=10.0, rgb=(0.28, 0.33, 0.41))

    sx, sy_top = _x(0.62), _y(0.795)
    sw, sh = _x(0.30), PAGE_H * 0.100
    _rect(ops, sx, sy_top - sh, sw, sh, width=0.85, stroke_rgb=(0.72, 0.77, 0.83), dash="4 3")
    # Box caption sits below y=0.942 (outside detect_signature_crop's 0.76..0.94 window)
    _text(ops, sx + 22.0, _y(0.948), "Sign inside box (blue / black pen)", font="F1", size=7.5, rgb=(0.52, 0.57, 0.65))

    # Footer guidance (y >= 0.955, well below y_sig + 0.02 so OCR never mixes it with address/phone)
    _line(ops, _x(0.08), _y(0.955), _x(0.92), _y(0.955), width=0.6, rgb=(0.86, 0.89, 0.92))
    _text(
        ops,
        _x(0.08),
        _y(0.969),
        "Address guide: L1 Door No & Street  |  L2 Area / Village  |  L3 Taluk (TK), District (DT)  |  L4 6-digit PIN",
        font="F1",
        size=7.4,
        rgb=(0.42, 0.47, 0.55),
    )
    _text(
        ops,
        _x(0.08),
        _y(0.982),
        "Tip: Write in CAPITAL letters with a dark blue or black pen. Paste photo top-right & sign bottom-right.",
        font="F1",
        size=7.4,
        rgb=(0.42, 0.47, 0.55),
    )

    stream = "\n".join(ops).encode("latin-1")

    # Assemble clean PDF 1.4 object graph with AcroForm widgets
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    # 1: Catalog (placeholder updated once AcroForm is built)
    catalog_id = add_obj(b"")
    # 2: Pages
    pages_id = add_obj(b"")
    # 3: Fonts
    f1_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f2_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    # 4: Content stream
    content_id = add_obj(
        f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream"
    )
    # 5: Page (placeholder updated with Annots)
    page_id = add_obj(b"")

    annot_ids: list[int] = []
    for w in widgets:
        x1, y1, x2, y2 = w["rect"]
        w_obj = (
            f"<< /Type /Annot /Subtype /Widget /FT /Tx /T ({_pdf_escape(w['name'])}) "
            f"/Rect [{x1:.2f} {y1:.2f} {x2:.2f} {y2:.2f}] /P {page_id} 0 R "
            f"/F 4 /DA (/F1 11 Tf 0.05 0.07 0.14 rg) >>"
        ).encode("latin-1")
        annot_ids.append(add_obj(w_obj))

    annot_refs = " ".join(f"{aid} 0 R" for aid in annot_ids)
    objects[page_id - 1] = (
        f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {PAGE_W:.2f} {PAGE_H:.2f}] "
        f"/Resources << /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R >> >> "
        f"/Contents {content_id} 0 R /Annots [{annot_refs}] >>"
    ).encode("latin-1")
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{page_id} 0 R] /Count 1 >>".encode("latin-1")
    objects[catalog_id - 1] = (
        f"<< /Type /Catalog /Pages {pages_id} 0 R "
        f"/AcroForm << /Fields [{annot_refs}] /NeedAppearances true "
        f"/DR << /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R >> >> /DA (/F1 11 Tf 0 0 0 rg) >> >>"
    ).encode("latin-1")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("latin-1"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("latin-1")
    )
    return bytes(out)
