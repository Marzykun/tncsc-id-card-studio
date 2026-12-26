# Offline PP-OCRv6 ONNX Model Drop-In Slot

Place your existing pre-trained ONNX binaries from v1.0 at these exact paths (they are intentionally NOT bundled here):

```text
models/
├── det/
│   └── inference.onnx   # SHA-256: 2f0463ba51af55a9f49cae1f18cf905c578d4752236c30456325c817d8e47a1b
├── rec/
│   ├── inference.onnx   # SHA-256: f6ee9c86013fdd02cf9dfdf311813e1f2fe56e83d2b5f12994617dfa05d3b9cb
│   └── alphabet.json    # Character dictionary
└── provenance.json
```

`core/local_ocr.py` verifies both SHA-256 checksums before loading via `core/onnx_numpy.py`.
If either file is missing, the desktop app raises a clear, actionable message telling you which file to copy in.
