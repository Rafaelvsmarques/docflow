# Validation record — local

Executed in the available development environment, Python 3.12.16.

- `python -m unittest discover -s tests -v`: **16 tests passed, 0 failures, 0 skipped**, including an actual Poppler extraction of a generated synthetic PDF and actual Tesseract OCR of a synthetic image generated using Pillow.
- `node --check docflow/web/app.js`: exit code 0 (syntax check only).
- `python -m compileall -q docflow`: exit code 0.

The checks include input bounds and signatures; Portuguese labels; decimal and date normalization; actual document extraction; SQL persistence across reopen; validation; export gating and formula mitigation; history; optimistic revision conflict; local HTTP round trip; static asset delivery; security headers; cross-origin and Host filtering; malformed request handling.

Observed test duration ~0.8 seconds for the 16-test suite on this environment. This is **not** a document-throughput benchmark. Optional PDF/OCR tests may skip on machines lacking helpers or Pillow. Docker, remote CI and full browser interaction tests were not run. No test coverage percentage was measured.
