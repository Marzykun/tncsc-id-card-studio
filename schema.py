"""Strict TNCSC v2.0 employee record schema, normalization & validation.

Key v2.0 upgrades:
- Smart Indian address title-casing (1ST FLOOR -> 1st Floor, ANNA NAGAR -> Anna Nagar,
  preserves TNCSC, PO, PIN, TK, DT, NO acronyms)
- Aadhaar formatting: 12 digits -> 'XXXX XXXX XXXX'
- Blood group normalization: 'A+ve', 'a +', 'O POS' -> 'A+', 'O+'
- Date normalization: DD.MM.YYYY / DD/MM/YYYY / DD-MM-YYYY -> 'DD-MM-YYYY'
"""
from __future__ import annotations

import datetime as dt
import re

FIELDS: tuple[str, ...] = (
    "name",
    "designation",
    "ecpf_no",
    "address_line1",
    "address_line2",
    "address_taluk",
    "address_district",
    "address_pincode",
    "contact_no1",
    "contact_no2",
    "blood_group",
    "dob",
    "aadhaar_no",
    "photo_path",
    "signature_path",
)

PRESERVED_ACRONYMS: frozenset[str] = frozenset({
    "TNCSC", "PO", "PIN", "TK", "DT", "II", "III", "IV", "VI", "VII", "VIII",
    "NH", "SH", "SBI", "LIC", "BHEL", "TNHB", "SIDCO", "OMR", "GST", "ECR", "KK",
    "TTK", "NSK", "SMS", "PWD", "EB", "RTO", "HPO", "SO", "BO", "PH", "DRO", "SRM",
})

DESIGNATION_ALIASES: dict[str, str] = {
    "ASSITANT": "ASSISTANT",
    "ASST": "ASSISTANT",
    "J.A": "JUNIOR ASSISTANT",
    "J:A": "JUNIOR ASSISTANT",
    "JA": "JUNIOR ASSISTANT",
    "JR. ASST": "JUNIOR ASSISTANT",
    "JR ASST": "JUNIOR ASSISTANT",
    "JR.ASST": "JUNIOR ASSISTANT",
    "SUPDT": "SUPERINTENDENT",
    "DY. MANAGER": "DEPUTY MANAGER",
    "DY MANAGER": "DEPUTY MANAGER",
    "BILLCLERK": "BILL CLERK",
}

_ORDINAL_RE = re.compile(r"^\d+(?:ST|ND|RD|TH)$", re.IGNORECASE)
_TOKEN_RE = re.compile(r"^([^A-Za-z0-9]*)([A-Za-z0-9][A-Za-z0-9.\-/'&]*)([^A-Za-z0-9]*)$")


def empty_record() -> dict[str, str]:
    return {key: "" for key in FIELDS}


def coerce_record(value: dict) -> dict[str, str]:
    if not isinstance(value, dict) or set(value) != set(FIELDS):
        raise ValueError("Record keys must match the locked TNCSC schema exactly")
    return {key: str(value[key] or "").strip() for key in FIELDS}


def smart_title_case_address(value: str) -> str:
    """Convert uppercase Indian postal address text into clean Title Case.

    - ANNA NAGAR -> Anna Nagar
    - 1ST FLOOR, 3RD CROSS, 2ND STREET -> 1st Floor, 3rd Cross, 2nd Street
    - 24/A -> 24/A (keeps single-letter door number suffix uppercase)
    - Preserves TNCSC, PO, PIN, TK, DT, NO acronyms.
    """
    collapsed = re.sub(r"\s+", " ", str(value or "")).strip()
    if not collapsed:
        return ""

    out_tokens: list[str] = []
    for raw_token in collapsed.split(" "):
        m = _TOKEN_RE.match(raw_token)
        if not m:
            out_tokens.append(raw_token)
            continue
        prefix, core, suffix = m.groups()
        parts = re.split(r"([/-])", core)
        rebuilt: list[str] = []
        for idx, part in enumerate(parts):
            if part in ("/", "-", ""):
                rebuilt.append(part)
                continue
            upper = part.upper()
            bare = upper.replace(".", "")
            if bare in PRESERVED_ACRONYMS:
                rebuilt.append(upper if "." in part else bare)
            elif _ORDINAL_RE.match(part):
                rebuilt.append(part.lower())
            elif part[0].isdigit():
                rebuilt.append(part.lower())
            elif idx >= 2 and parts[idx - 1] == "/" and parts[idx - 2].isdigit() and len(part) == 1:
                rebuilt.append(upper)
            else:
                rebuilt.append(part[0].upper() + part[1:].lower())
        out_tokens.append(f"{prefix}{''.join(rebuilt)}{suffix}")
    return " ".join(out_tokens)


def normalize_aadhaar(raw: str) -> str:
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 12:
        return f"{digits[:4]} {digits[4:8]} {digits[8:12]}"
    return str(raw or "").strip()


def normalize_blood_group(raw: str) -> str:
    clean = re.sub(r"[\s:\"'(),.\ufffd]+", "", str(raw or "").upper())
    if not clean:
        return ""
    if clean.startswith("0"):
        clean = "O" + clean[1:]
    clean = re.sub(r"VE\+", "+VE", re.sub(r"VE-", "-VE", clean))
    match = re.fullmatch(
        r"(A1B|A1|AB|A|B|O)(\+|\-|P|\+?POS(?:ITIVE|V)?|\-?NEG(?:ATIVE|V)?|\+VE|\-VE|TVE)",
        clean,
    )
    if not match:
        return str(raw or "").strip()
    is_neg = match[2].startswith("-") or "NEG" in match[2]
    return match[1] + ("-" if is_neg else "+")


def normalize_date(raw: str) -> str:
    """Normalize DD.MM.YYYY, DD/MM/YYYY, DD-MM-YYYY, or YYYY-MM-DD into DD-MM-YYYY."""
    clean = str(raw or "").strip().strip(".")
    if not clean:
        return ""
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(clean, fmt).strftime("%d-%m-%Y")
        except ValueError:
            pass
    for pat in (
        r"^(\d{1,2})\D+(\d{1,2})\D+(\d{4})$",
        r"^(\d{2})1(\d{2})\D+(\d{4})$",
        r"^(\d{2})(\d{2})(\d{4})$",
    ):
        m = re.fullmatch(pat, clean)
        if m:
            try:
                return dt.datetime(int(m[3]), int(m[2]), int(m[1])).strftime("%d-%m-%Y")
            except ValueError:
                pass
    return clean


def normalize_record(value: dict) -> dict[str, str]:
    record = coerce_record(value)
    desig = re.sub(r"\s+", " ", record["designation"].upper()).strip()
    record["designation"] = DESIGNATION_ALIASES.get(desig, desig)
    record["name"] = re.sub(r"\s+", " ", record["name"].upper()).strip()
    record["ecpf_no"] = re.sub(r"[^A-Z0-9/]", "", re.sub(r"[\s:.\-]+", "", record["ecpf_no"].upper()))

    for key in ("address_line1", "address_line2", "address_taluk", "address_district"):
        record[key] = smart_title_case_address(record[key])

    record["address_pincode"] = re.sub(r"\D", "", record["address_pincode"])
    record["contact_no1"] = re.sub(r"\D", "", record["contact_no1"])
    record["contact_no2"] = re.sub(r"\D", "", record["contact_no2"])
    record["blood_group"] = normalize_blood_group(record["blood_group"])
    record["dob"] = normalize_date(record["dob"])
    record["aadhaar_no"] = normalize_aadhaar(record["aadhaar_no"])
    return record


def validate_record(record: dict[str, str]) -> dict[str, str]:
    issues: dict[str, str] = {}
    for key in FIELDS:
        val = str(record.get(key, "")).strip()
        if "\ufffd" in val:
            issues[key] = "Correct unsupported OCR characters"
            continue
        if not val and key not in {"contact_no2", "photo_path", "signature_path"}:
            issues[key] = "Required"

    ecpf = str(record.get("ecpf_no", "")).strip().upper()
    if ecpf and not re.fullmatch(r"(?:\d{5,8}|\d{4,7}/[A-Z0-9]{1,4})", ecpf):
        issues["ecpf_no"] = "e.g. 196305 or 18086/LR"

    for key, length in (
        ("address_pincode", 6),
        ("contact_no1", 10),
        ("contact_no2", 10),
    ):
        val = str(record.get(key, "")).strip()
        if val and not re.fullmatch(rf"\d{{{length}}}", val):
            issues[key] = f"Enter {length} digits"

    aadhaar_digits = re.sub(r"\s+", "", str(record.get("aadhaar_no", "")))
    if aadhaar_digits and not re.fullmatch(r"\d{12}", aadhaar_digits):
        issues["aadhaar_no"] = "Enter 12 digits"

    dob = str(record.get("dob", "")).strip()
    try:
        parsed = dt.datetime.strptime(dob, "%d-%m-%Y").date()
        if parsed > dt.date.today():
            raise ValueError("Future date")
    except ValueError:
        issues["dob"] = "Use DD-MM-YYYY"

    blood = str(record.get("blood_group", "")).strip()
    if blood and not re.fullmatch(r"(?:A1B|A1|AB|A|B|O)[+-]", blood):
        issues["blood_group"] = "Use A+, B-, O+, AB+, etc."

    return issues
