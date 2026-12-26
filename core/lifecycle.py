"""Native pywebview (WebView2) desktop window lifecycle & security hardening.

Replaces v1 Microsoft Edge --app mode:
- No Edge icon in taskbar / Alt-Tab
- Native title, native icon (assets/icon.ico), disabled right-click/devtools in prod
- Smart responsive centered sizing: 82% width x 85% height (clamped 1024x700 .. 1440x900)
- Random loopback free port (127.0.0.1:<free_port>) + per-session X-Session-Token
"""
from __future__ import annotations

import ctypes
import socket
from pathlib import Path
from typing import Tuple

from core.version import APP_NAME


def pick_free_port(host: str = "127.0.0.1") -> int:
    """Bind an ephemeral loopback port and release it for ThreadingHTTPServer."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        sock.listen(1)
        return int(sock.getsockname()[1])


def primary_screen_size() -> Tuple[int, int]:
    """Detect primary monitor resolution via ctypes (Windows) or fallback."""
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass
        width = int(user32.GetSystemMetrics(0))
        height = int(user32.GetSystemMetrics(1))
        if width >= 640 and height >= 480:
            return width, height
    except Exception:
        pass
    try:
        import webview  # type: ignore[import-not-found]
        if webview.screens:
            scr = webview.screens[0]
            return int(scr.width), int(scr.height)
    except Exception:
        pass
    return 1440, 900


def compute_window_geometry(screen_w: int, screen_h: int) -> Tuple[int, int, int, int]:
    """Compute centered window rect at 82% x 85%, clamped to [1024x700 .. 1440x900]."""
    win_w = max(1024, min(1440, round(screen_w * 0.82)))
    win_h = max(700, min(900, round(screen_h * 0.85)))
    # Respect screens smaller than minimum clamp gracefully
    win_w = min(win_w, max(800, screen_w - 24))
    win_h = min(win_h, max(600, screen_h - 48))
    x = max(0, (screen_w - win_w) // 2)
    y = max(0, (screen_h - win_h) // 2)
    return win_w, win_h, x, y


class DesktopBridge:
    """Native window actions exposed safely to JS via window.pywebview.api."""

    def __init__(self) -> None:
        self._window = None

    def attach(self, window) -> None:
        self._window = window

    def choose_folder(self, initial_dir: str = "") -> str:
        """Open native Windows folder picker dialog inside WebView2."""
        import webview  # type: ignore[import-not-found]
        if self._window is None:
            return ""
        result = self._window.create_file_dialog(
            webview.FOLDER_DIALOG,
            directory=initial_dir or "",
        )
        if result and len(result) > 0:
            return str(result[0])
        return ""

    def save_file_copy(self, suggested_name: str, initial_dir: str = "", file_types: tuple[str, ...] | None = None) -> str:
        """Open native Windows Save As dialog inside WebView2."""
        import webview  # type: ignore[import-not-found]
        if self._window is None:
            return ""
        kwargs: dict = {
            "directory": initial_dir or "",
            "save_filename": suggested_name,
        }
        if file_types:
            kwargs["file_types"] = file_types
        result = self._window.create_file_dialog(webview.FileDialog.SAVE, **kwargs)
        if isinstance(result, (list, tuple)):
            return str(result[0]) if result else ""
        return str(result or "")

    def choose_batch_files(self) -> list[str]:
        """Open native multi-select dialog for images and multi-page PDFs."""
        import webview  # type: ignore[import-not-found]
        if self._window is None:
            return []
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=True,
            file_types=("Scan Files (*.jpg;*.jpeg;*.png;*.webp;*.pdf)", "All Files (*.*)"),
        )
        return [str(p) for p in result] if result else []


def launch_native_window(
    url: str,
    icon_path: Path,
    bridge: DesktopBridge,
    on_closed,
    debug: bool = False,
) -> None:
    """Create and run the native WebView2 desktop window."""
    try:
        import webview  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "pywebview is required for the native desktop window. "
            "Run Setup.bat or: pip install pywebview"
        ) from exc

    sw, sh = primary_screen_size()
    win_w, win_h, x, y = compute_window_geometry(sw, sh)

    window = webview.create_window(
        title=APP_NAME,
        url=url,
        width=win_w,
        height=win_h,
        x=x,
        y=y,
        min_size=(1024, 700),
        resizable=True,
        confirm_close=False,
        js_api=bridge,
    )
    bridge.attach(window)
    window.events.closed += on_closed

    start_kwargs = {
        "gui": "edgechromium",
        "debug": debug,
        "http_server": False,
        "private_mode": True,
    }
    webview.settings["ALLOW_DOWNLOADS"] = True
    if icon_path.is_file():
        start_kwargs["icon"] = str(icon_path)
    try:
        webview.start(**start_kwargs)
    except TypeError:
        start_kwargs.pop("icon", None)
        webview.start(**start_kwargs)
