# AI usage disclosure / Declaração de uso de IA

This portfolio MVP was produced with ChatGPT/Codex agent assistance in the user's authorized workspace. AI generated the initial implementation, tests, interface and documentation; the agent then ran automated tests, inspected output and corrected date validation and reviewed input handling. This is not independent human-written code, and no manual review or proficiency by the portfolio owner has been inferred.

- Runtime classifier: keyword/rule-based deterministic logic, **not** a generative model.
- OCR: optional local Tesseract; PDF text: optional local Poppler.
- Validated: actual unit/integration/HTTP tests, real synthetic PDF and PNG extraction, Python compile check and JavaScript syntax check; see TEST_RESULTS.md.
- Not validated: production security, accessibility audit, full browser interaction, remote CI runs, Docker build, OCR accuracy on real-world files, performance at scale, regulatory suitability.

The owner should reproduce tests, study and modify the application and describe it as AI-assisted work, never claim unsupported development experience. No sensitive or customer data was used. No benchmark or business outcome was invented.
