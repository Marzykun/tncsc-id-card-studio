"""Strict separation between read-only application code and update-safe user data.

- APP_DIR:  installation folder containing code, assets/, models/, config/ (read-only)
- DATA_DIR: %LOCALAPPDATA%\\TNCSC_ID_Card_Studio\\ (Windows) or XDG data dir (dev)
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = APP_DIR / "assets"
CARD_ASSETS_DIR = ASSETS_DIR / "card"
FONTS_DIR = ASSETS_DIR / "fonts"
CONFIG_DIR = APP_DIR / "config"
MODELS_DIR = APP_DIR / "models"
UI_DIR = APP_DIR / "ui"


def resolve_data_dir(override: Path | None = None) -> Path:
    """Resolve the persistent user data directory outside APP_DIR."""
    if override is not None:
        base = override.expanduser().resolve()
    elif os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        base = Path(local_app_data) / "TNCSC_ID_Card_Studio"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "TNCSC_ID_Card_Studio"
    else:
        xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        base = Path(xdg) / "TNCSC_ID_Card_Studio"

    for sub in (base, base / "queue", base / "custom_assets", base / "exports", base / "logs"):
        sub.mkdir(parents=True, exist_ok=True)
    return base


class AppPaths:
    """Grouped filesystem paths for a running Studio instance."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.app_dir = APP_DIR
        self.data_dir = resolve_data_dir(data_dir)
        self.queue_dir = self.data_dir / "queue"
        self.custom_assets_dir = self.data_dir / "custom_assets"
        self.exports_dir = self.data_dir / "exports"
        self.logs_dir = self.data_dir / "logs"
        self.queue_state_file = self.data_dir / "queue_state.json"
        self.settings_file = self.data_dir / "settings.json"
        self.startup_log = self.logs_dir / "startup.log"

    def item_dir(self, item_id: str) -> Path:
        safe_id = "".join(ch for ch in item_id if ch.isalnum() or ch in ("-", "_"))
        if not safe_id:
            raise ValueError("Invalid queue item identifier")
        target = (self.queue_dir / safe_id).resolve()
        if target.parent != self.queue_dir.resolve():
            raise ValueError("Path traversal blocked")
        target.mkdir(parents=True, exist_ok=True)
        return target


def atomic_write_bytes(target: Path, payload: bytes, retries: int = 6) -> None:
    """Atomically write bytes with a Windows file-lock retry loop."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    tmp.write_bytes(payload)
    try:
        for attempt in range(retries):
            try:
                os.replace(tmp, target)
                return
            except PermissionError:
                if attempt == retries - 1:
                    raise
                time.sleep(0.025 * (attempt + 1))
    finally:
        if tmp.exists():
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def atomic_write_json(target: Path, data: Any, retries: int = 6) -> None:
    """Atomically persist formatted UTF-8 JSON."""
    encoded = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
    atomic_write_bytes(target, encoded, retries=retries)


def load_json_safe(target: Path, default: Any) -> Any:
    if not target.is_file():
        return default
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default
