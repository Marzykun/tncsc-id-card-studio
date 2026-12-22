"""Hybrid cloud extraction: NVIDIA NIM vision reading + Gemini Google Search address grounding."""
from __future__ import annotations

import base64
import io
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image

from schema import empty_record, normalize_record

TEXT_FIELDS = (
    "name", "designation", "ecpf_no", "address_line1", "address_line2",
    "address_taluk", "address_district", "address_pincode", "contact_no1",
    "contact_no2", "blood_group", "dob", "aadhaar_no",
)

NVIDIA_ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"

_EXTRACT_PROMPT = (
    "You are extracting employee ID card details from a scanned TNCSC form in Tamil Nadu, India. "
    "Read the handwritten values carefully, ignoring printed field labels, crossed-out text, circled serial numbers, and rubber stamps. "
    "If any address line is written in Tamil script, transliterate/translate it accurately into English uppercase. "
    "Normalize designation abbreviations like J.A / JR. ASST to JUNIOR ASSISTANT and ASSITANT to ASSISTANT. "
    "Return ONLY a JSON object with exact keys: "
    + ", ".join(TEXT_FIELDS)
    + ". Use empty string \"\" for any field not written on the form. "
    "Format dob as DD/MM/YYYY, blood_group as e.g. 'O +ve' or 'AB +ve', aadhaar_no as 12 digits, ecpf_no and address_pincode as 6 digits, and contact numbers as 10 digits."
)

_RECORD_SCHEMA = {
    "type": "object",
    "properties": {field: {"type": "string"} for field in TEXT_FIELDS},
    "required": list(TEXT_FIELDS),
}

_ADDRESS_SCHEMA = {
    "type": "object",
    "properties": {
        "address_line1": {"type": "string"},
        "address_line2": {"type": "string"},
        "address_taluk": {"type": "string"},
        "address_district": {"type": "string"},
        "address_pincode": {"type": "string"},
        "verification_note": {"type": "string"},
    },
    "required": [
        "address_line1", "address_line2", "address_taluk",
        "address_district", "address_pincode", "verification_note",
    ],
}


def _jpeg_base64(image: Image.Image, max_side: int = 1600) -> str:
    copy = image.convert("RGB")
    copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    copy.save(buf, format="JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _post_json(url: str, headers: dict[str, str], payload: dict, timeout: int = 45) -> dict:
    req = Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    try:
        with urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise ValueError(f"AI API error ({exc.code}): {detail}") from exc
    except URLError as exc:
        raise ValueError(f"AI API connection failed: {exc.reason}") from exc


def _parse_json_object(text: str) -> dict:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1)
    else:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(0)
    return json.loads(cleaned)


def _extract_gemini_text_and_sources(data: dict) -> tuple[str, list[dict[str, str]]]:
    texts: list[str] = []
    sources: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    steps = data.get("steps") or []
    for step in steps:
        if step.get("type") != "model_output":
            continue
        for block in step.get("content") or []:
            if block.get("type") == "text" and block.get("text"):
                texts.append(block["text"])
            for ann in block.get("annotations") or []:
                url = ann.get("url")
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    sources.append({"title": ann.get("title", ""), "url": url})
    if not texts:
        for out in data.get("outputs") or []:
            if out.get("type") == "text" and out.get("text"):
                texts.append(out["text"])
    return "\n".join(texts).strip(), sources


def _nvidia_vision_extract(image: Image.Image, api_key: str, model: str) -> dict[str, str]:
    b64 = _jpeg_base64(image)
    payload = {
        "model": model,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": _EXTRACT_PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ],
        }],
        "temperature": 0.1,
        "max_tokens": 1024,
    }
    data = _post_json(
        NVIDIA_ENDPOINT,
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "Accept": "application/json"},
        payload,
    )
    choices = data.get("choices") or []
    content = choices[0].get("message", {}).get("content", "") if choices else ""
    if not content:
        raise ValueError("NVIDIA NIM returned an empty response")
    parsed = _parse_json_object(content)
    record = empty_record()
    for field in TEXT_FIELDS:
        record[field] = str(parsed.get(field) or "").strip()
    return record


def _gemini_vision_and_search(image: Image.Image, api_key: str, model: str) -> tuple[dict[str, str], list[dict[str, str]]]:
    b64 = _jpeg_base64(image)
    payload = {
        "model": model,
        "input": [
            {"type": "text", "text": _EXTRACT_PROMPT + " Use Google Search to verify any Tamil Nadu post office, taluk, district, and 6-digit pincode."},
            {"type": "image", "data": b64, "mime_type": "image/jpeg"},
        ],
        "tools": [{"type": "google_search"}],
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": _RECORD_SCHEMA,
        },
    }
    data = _post_json(
        GEMINI_ENDPOINT,
        {"x-goog-api-key": api_key, "Content-Type": "application/json", "Api-Revision": "2026-05-20"},
        payload,
    )
    text, sources = _extract_gemini_text_and_sources(data)
    if not text:
        raise ValueError("Gemini API returned an empty response")
    parsed = _parse_json_object(text)
    record = empty_record()
    for field in TEXT_FIELDS:
        record[field] = str(parsed.get(field) or "").strip()
    return record, sources


def _gemini_verify_address(record: dict[str, str], api_key: str, model: str) -> tuple[dict[str, str], list[dict[str, str]], str]:
    addr_input = {k: record[k] for k in ("address_line1", "address_line2", "address_taluk", "address_district", "address_pincode")}
    if not any(addr_input.values()):
        return record, [], ""
    prompt = (
        "Verify and complete this Tamil Nadu, India employee postal address using Google Search. "
        "Keep door number and street in address_line1 faithful to the input. "
        "Fix OCR spelling in area/village/post office (address_line2), resolve the official Taluk (address_taluk) and District (address_district), "
        "and verify or fill the exact 6-digit India Post PIN code (address_pincode). "
        "Return uppercase values without '(tk)' or '(dt)' suffixes in taluk/district.\n"
        f"Input JSON: {json.dumps(addr_input, ensure_ascii=False)}"
    )
    payload = {
        "model": model,
        "input": prompt,
        "tools": [{"type": "google_search"}],
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": _ADDRESS_SCHEMA,
        },
    }
    data = _post_json(
        GEMINI_ENDPOINT,
        {"x-goog-api-key": api_key, "Content-Type": "application/json", "Api-Revision": "2026-05-20"},
        payload,
    )
    text, sources = _extract_gemini_text_and_sources(data)
    if not text:
        return record, sources, ""
    parsed = _parse_json_object(text)
    updated = dict(record)
    for key in ("address_line1", "address_line2", "address_taluk", "address_district", "address_pincode"):
        val = str(parsed.get(key) or "").strip()
        if val:
            updated[key] = val
    return updated, sources, str(parsed.get("verification_note") or "").strip()


def extract_hybrid(
    image: Image.Image,
    nvidia_key: str = "",
    gemini_key: str = "",
    nvidia_model: str = "",
    gemini_model: str = "",
) -> tuple[dict[str, str], dict]:
    """Run NVIDIA NIM vision + Gemini Google Search address grounding."""
    started = time.monotonic()
    nv_key = (nvidia_key or os.environ.get("NVIDIA_API_KEY", "")).strip()
    gm_key = (gemini_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    nv_model = (nvidia_model or os.environ.get("NVIDIA_MODEL") or DEFAULT_NVIDIA_MODEL).strip()
    gm_model = (gemini_model or os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()

    if not nv_key and not gm_key:
        raise ValueError("Configure an NVIDIA NIM API key or Google AI Studio Gemini API key first")

    sources: list[dict[str, str]] = []
    note = ""
    stages: list[str] = []

    if nv_key:
        raw_record = _nvidia_vision_extract(image, nv_key, nv_model)
        stages.append(f"NVIDIA Vision ({nv_model})")
        if gm_key:
            raw_record, sources, note = _gemini_verify_address(raw_record, gm_key, gm_model)
            stages.append(f"Gemini Search ({gm_model})")
    else:
        raw_record, sources = _gemini_vision_and_search(image, gm_key, gm_model)
        stages.append(f"Gemini Vision + Search ({gm_model})")

    normalized = normalize_record(raw_record)
    warning = f"Extracted via {' -> '.join(stages)}. Verify all values against the scan before export."
    if note:
        warning += f" Address check: {note}"

    return normalized, {
        "method": "hybrid",
        "stages": stages,
        "address_sources": sources,
        "raw_text": {k: raw_record[k] for k in TEXT_FIELDS if raw_record[k]},
        "seconds": round(time.monotonic() - started, 2),
        "warning": warning,
    }
