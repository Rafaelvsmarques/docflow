# Roadmap / Backlog

This is a working MVP, not a production product.

- [x] UTF-8 ingest and deterministic category/field extraction
- [x] optional text-PDF and image OCR processing
- [x] field validation, human review and approved-only CSV
- [x] processing history, revision conflict handling and metrics
- [x] functional HTTP/storage/extraction tests
- [ ] Evaluate extraction on a synthetic benchmark with many layouts, including Portuguese OCR
- [ ] Add page-aware extraction and more robust parsing, no hallucinated values
- [ ] Introduce job queue and resource limits, structured failure/audit logs and pagination
- [ ] Add authenticated actors, per-document authorization, encrypted storage, deletion/retention policy
- [ ] Review dependencies/tools and threat model before accepting untrusted documents
- [ ] Add browser-level interaction and accessibility tests
- [ ] Validate Docker workflow on a local machine
- [ ] Investigate optional local-language model only after baseline evaluation

## Acceptance criteria for next milestone

Publish the synthetic benchmark, per-field match counts, failure cases and reliable reproduction command; preserve explicit validation and human approval. Do not claim reduction in processing time without measurements.
