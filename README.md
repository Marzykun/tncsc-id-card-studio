# TNCSC ID Card Studio v2.0

Production-grade Windows desktop upgrade for **Tamil Nadu Civil Supplies Corporation** ID card extraction, verification, and **57 × 87 mm** 300 DPI PNG/JPEG export.

## Key Upgrades in v2.0
- **Native WebView2 Window (`core/lifecycle.py`)**: Replaces Edge `--app` mode with `pywebview`, centered at `82% × 85%` (clamped `1024×700` to `1440×900`), native icon, disabled context menu/devtools in production, free loopback port, and `X-Session-Token` protection.
- **Update-Safe Storage (`core/paths.py`)**: Keeps code, `models/`, and `assets/` read-only in `APP_DIR` while storing queue state, settings, custom overrides, logs, and export backups in `%LOCALAPPDATA%\TNCSC_ID_Card_Studio\`.
- **Batch Queue & Background OCR (`core/queue_manager.py`, `core/worker.py`)**: Multi-image and multi-page PDF import with ordered lifecycle (`QUEUED` → `EXTRACTING` → `READY_FOR_REVIEW` → `REVIEWED` → `EXPORTED`), single-worker daemon OCR thread, atomic JSON writes with Windows retry loop, and `Export All Reviewed` ZIP export.
- **Single-Source Card Spec (`core/card_spec.py`)**: Exposes `GET /api/card-spec` to drive both the live SVG preview and Pillow 300/600 DPI renderer plus standalone CorelDRAW-ready `.svg` vector export. Zero black outer border on front or back. Uses native built-in Windows **Arial** first (with Segoe UI/Calibri/Liberation Sans fallback) so zero 3rd-party font downloads are required.
- **Branch Signature Routing & Artifact Cleaning**: Routes `signature_north.png` (green ink) and `signature_south.png` (blue ink) with NumPy row-density cleaning to remove dark horizontal bottom scan artifact bars.
- **Smart Normalization (`schema.py`)**: Title-cases Indian addresses (`1ST FLOOR, 3RD CROSS` → `1st Floor, 3rd Cross`), keeps acronyms/door codes (`TNCSC`, `PO`, `PIN`, `TK`, `DT`, `NO`, `24/A`), formats Aadhaar `XXXX XXXX XXXX`, blood group `A+`/`O+`/`AB-`, and DOB `DD-MM-YYYY`.
- **GitHub Releases Auto-Updater (`updater.py`)**: Non-blocking version check (`v2.0.0`) with safe ZIP extraction skipping `.venv/`, `models/`, `.git/`, `output/`, and `DATA_DIR`.

## Drop-In Migration from v1.0
1. Copy your existing `models/` directory (`det/inference.onnx`, `rec/inference.onnx`, `rec/alphabet.json`) and `assets/icon.ico` + `assets/tncsc_logo.png` into this folder.
2. No third-party font installation is required — the renderer automatically uses built-in Windows **Arial** (metric-compatible with Liberation Sans and native to CorelDRAW).
3. Double-click **`Setup.bat`** once to install dependencies (`pywebview`, `Pillow`, `NumPy`, `pypdfium2`) and create the Desktop shortcut.
4. Launch daily via the Desktop shortcut or **`launch_app.bat`**.

> Physical card specification: Official TNCSC portrait cards are **57 × 87 mm** at 300 DPI (**`673 × 1028 px`**) or crisp 600 DPI (**`1346 × 2056 px`**). Exports are **PNG, JPEG, and CorelDRAW-ready vector `.svg`** (zero PDF output).
