"""Non-blocking GitHub Releases auto-updater.

Safely replaces read-only code inside APP_DIR while strictly skipping:
- %LOCALAPPDATA%\\TNCSC_ID_Card_Studio\\ (DATA_DIR — never touched)
- models/ (preserved so local ONNX weights are never overwritten)
- .venv/ (preserved so installed packages remain intact)
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from core.paths import APP_DIR
from core.version import APP_VERSION, GITHUB_RELEASES_API, GITHUB_RELEASES_URL

SKIP_TOP_LEVEL = frozenset({".venv", "models", ".git", "output", "__pycache__"})


def parse_semver(tag: str) -> tuple[int, ...]:
    cleaned = re.sub(r"^v", "", str(tag or "").strip(), flags=re.IGNORECASE)
    parts = re.findall(r"\d+", cleaned)
    return tuple(int(p) for p in parts[:3]) if parts else (0, 0, 0)


def is_newer_version(latest_tag: str, current_version: str = APP_VERSION) -> bool:
    return parse_semver(latest_tag) > parse_semver(current_version)


def check_for_updates(timeout: int = 6) -> dict[str, Any]:
    """Query GitHub Releases API without raising on offline environments."""
    req = Request(
        GITHUB_RELEASES_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"TNCSC-ID-Card-Studio/{APP_VERSION}",
        },
    )
    try:
        with urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "current_version": APP_VERSION,
            "update_available": False,
            "error": str(exc),
            "releases_url": GITHUB_RELEASES_URL,
        }

    tag = str(data.get("tag_name") or "").strip()
    zip_url = str(data.get("zipball_url") or "")
    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "").lower()
        if name.endswith(".zip") and asset.get("browser_download_url"):
            zip_url = str(asset["browser_download_url"])
            break

    return {
        "ok": True,
        "current_version": APP_VERSION,
        "latest_version": tag.lstrip("vV"),
        "tag_name": tag,
        "update_available": bool(tag) and is_newer_version(tag, APP_VERSION),
        "download_url": zip_url,
        "release_notes": str(data.get("body") or "")[:1200],
        "releases_url": str(data.get("html_url") or GITHUB_RELEASES_URL),
    }


def apply_update(download_url: str, target_dir: Path = APP_DIR, timeout: int = 45) -> dict[str, Any]:
    """Download a GitHub release zip and extract updated code files into APP_DIR."""
    if not download_url.startswith("https://"):
        raise ValueError("Update URL must use HTTPS")

    req = Request(download_url, headers={"User-Agent": f"TNCSC-ID-Card-Studio/{APP_VERSION}"})
    with urlopen(req, timeout=timeout) as resp:
        payload = resp.read()

    if len(payload) > 150 * 1024 * 1024:
        raise ValueError("Update archive exceeds 150 MB safety limit")

    updated_files = 0
    target_root = target_dir.resolve()

    with tempfile.TemporaryDirectory(prefix="tncsc-update-") as tmp_dir:
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            members = zf.namelist()
            # Detect single top-level GitHub zipball wrapper folder
            top_prefixes = {m.split("/", 1)[0] for m in members if "/" in m}
            strip_prefix = f"{next(iter(top_prefixes))}/" if len(top_prefixes) == 1 else ""

            for member in zf.infolist():
                if member.is_dir():
                    continue
                rel = member.filename
                if strip_prefix and rel.startswith(strip_prefix):
                    rel = rel[len(strip_prefix):]
                if not rel or rel.startswith("/") or ".." in Path(rel).parts:
                    continue
                top_name = Path(rel).parts[0]
                if top_name in SKIP_TOP_LEVEL:
                    continue

                dest = (target_root / rel).resolve()
                try:
                    dest.relative_to(target_root)
                except ValueError:
                    continue

                dest.parent.mkdir(parents=True, exist_ok=True)
                extracted = Path(tmp_dir) / f"f_{updated_files}"
                with zf.open(member) as src, extracted.open("wb") as out:
                    shutil.copyfileobj(src, out)
                os.replace(extracted, dest)
                updated_files += 1

    return {"ok": True, "updated_files": updated_files, "message": "Restarting app to apply update"}


def restart_app() -> None:
    """Re-exec the current Python process cleanly after applying an update."""
    os.execv(sys.executable, [sys.executable, *sys.argv])
