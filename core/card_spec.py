"""Single Source of Truth for TNCSC ID Card layout, colors, fonts & static labels.

Served directly to the frontend via GET /api/card-spec and consumed by
core/card_generator.py so preview and 300 DPI export NEVER drift.

Physical TNCSC Portrait: 57 x 87 mm
Pixel canvas at 300 DPI: 673 x 1028 px
Outer black border: DISABLED (draw_outer_border = False)
"""
from __future__ import annotations

import copy
import re
from typing import Any

WIDTH = round(57 / 25.4 * 300)   # 673 px
HEIGHT = round(87 / 25.4 * 300)  # 1028 px
MM_WIDTH = 57
MM_HEIGHT = 87
SAFE_MARGIN_MM = 2
DPI = 300

COLORS: dict[str, str] = {
    "green": "#00933f",  # C100 M0 Y100 K0 — Bill Clerk, Packer, Assistant, Junior Assistant
    "blue": "#291a5f",   # C100 M100 Y0 K0 — Superintendent
    "red": "#8a312b",    # C35 M95 Y95 K10 — Manager, Deputy Manager, Deputy Collector
}

BRANCHES: dict[str, dict[str, Any]] = {
    "north": {
        "key": "north",
        "label": "Chennai - North",
        "region_line": "CHENNAI - NORTH",
        "authority": ["DRO / Senior Regional Manager"],
        "signature": "signature_north.png",  # Green ink
        "signature_ink": "Green Ink",
    },
    "south": {
        "key": "south",
        "label": "Chennai - South",
        "region_line": "CHENNAI - SOUTH",
        "authority": ["REGIONAL MANAGER /", "DEPUTY COLLECTOR"],
        "signature": "signature_south.png",  # Blue ink
        "signature_ink": "Blue Ink",
    },
}

ROLE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("red", re.compile(r"\b(?:DEPUTY\s+)?MANAGER\b|\bDEPUTY\s+COLLECTOR\b")),
    ("blue", re.compile(r"\b(?:SUPERINTENDENT|SUPDT)\b")),
    (
        "green",
        re.compile(
            r"\b(?:BILL\s*CLERK|PACKER|(?:JUNIOR\s+)?ASSISTANT|ASST)\b"
            r"|(?<![A-Z0-9])J\.?\s*A\.?(?![A-Z0-9])"
        ),
    ),
)

CARD_SPEC: dict[str, Any] = {
    "version": "2.1.0",
    "width": WIDTH,
    "height": HEIGHT,
    "mm_width": MM_WIDTH,
    "mm_height": MM_HEIGHT,
    "safe_margin_mm": SAFE_MARGIN_MM,
    "dpi": DPI,
    "orientation": "portrait",
    "draw_outer_border": False,
    "fonts": {
        "regular": "LiberationSans-Regular.ttf",
        "bold": "LiberationSans-Bold.ttf",
        "css_family": 'Arial, "Liberation Sans", Helvetica, sans-serif',
    },
    "colors": COLORS,
    "branches": BRANCHES,
    "front": {
        "header_height": 224,
        "emblem_left": {"asset": "emblem_left.png", "x": 35, "y": 51, "width": 112, "height": 122, "badge_radius": 66},
        "emblem_right": {"asset": "emblem_right.png", "x": 530, "y": 50, "width": 112, "height": 124},
        "issuer_lines": [
            {"text": "TAMIL NADU CIVIL", "y": 44, "size": 22, "bold": True},
            {"text": "SUPPLIES CORPORATION", "y": 70, "size": 21, "bold": True},
            {"text": "CHENNAI - NORTH", "y": 96, "size": 20, "bold": True, "is_branch_line": True},
            {"text": "9, Conron Smith Road,", "y": 122, "size": 18, "bold": True},
            {"text": "Gopalapuram, Chennai - 600 086.", "y": 147, "size": 17, "bold": True},
            {"text": "Ph : 2835 1504 / 14 / 65", "y": 172, "size": 17, "bold": True},
        ],
        "photo": {"x": 215, "y": 254, "width": 243, "height": 316, "radius": 14, "stroke_width": 4},
        "name_y": 604,
        "name_size": 36,
        "designation_y": 664,
        "designation_size": 33,
        "designation_wrap_y": 658,
        "designation_wrap_gap": 36,
        "designation_wrap_size": 30,
        "ecpf_y": 726,
        "ecpf_wrap_y": 740,
        "ecpf_size": 32,
        "max_text_width": 620,
        "authority_signature": {"x": 432, "y": 828, "width": 188, "height": 74},
        "authority_bar": {"y": 910, "height": 38, "label": "Issuing Authority", "size": 22, "right_x": 622},
        "authority_single": {"y": 968, "size": 20, "center_x": 468},
        "authority_multi": {"start_y": 962, "line_gap": 25, "size": 19, "center_x": 482},
    },
    "back": {
        "header_height": 106,
        "label_x": 50,
        "colon_x": 266,
        "value_x": 292,
        "value_max_width": 344,
        "font_size": 27,
        "address_line_pitch": 36,
        "address_line_pitch_compact": 30,
        "address_max_lines": 7,
        "rows": [
            {"key": "address", "label": "Address", "y": 152},
            {"key": "contact", "label": "Contact No.", "y": 408},
            {"key": "blood_group", "label": "Blood Group", "y": 504},
            {"key": "dob", "label": "Date of Birth", "y": 574},
            {"key": "aadhaar_no", "label": "Aadhar No.", "y": 644},
        ],
        "holder_signature": {"x": 328, "y": 788, "width": 294, "height": 76},
        "holder_signature_label": {"x": 622, "y": 874, "text": "Holder\u2019s Signature", "size": 22},
        "footer_bar": {"y": 906, "height": 122},
        "footer_lines": [
            {"text": "The responsibility of a preservation of the I.D.", "y": 938, "size": 21},
            {"text": "Card is on the Card Holder It is not Transferable", "y": 970, "size": 21},
        ],
    },
}


def designation_color(designation: str) -> str | None:
    text = re.sub(r"\s+", " ", str(designation or "").upper()).strip()
    for color, pattern in ROLE_PATTERNS:
        if pattern.search(text):
            return color
    return None


def resolve_color(designation: str, requested: str = "blue") -> str:
    mapped = designation_color(designation)
    if mapped:
        return mapped
    return requested if requested in COLORS else "blue"


def get_card_spec_payload() -> dict[str, Any]:
    """Return a JSON-serializable deep copy of CARD_SPEC for /api/card-spec."""
    return copy.deepcopy(CARD_SPEC)
