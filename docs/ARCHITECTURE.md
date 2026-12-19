# Architecture and ADRs

## Components

1. Local browser: upload, dashboard, inspect extraction, edit fields, decision, history.
2. HTTP boundary: whitelist of static assets and JSON endpoints; method/size/origin/Host checks.
3. Extraction service: format and size checks → UTF-8 or optional external helper → words and labeled values → normalized fields + validation issues.
4. Review service: optimistic revision check → validation of desired state → transactional document update + event append.
5. Persistence: SQLite documents and events tables; parameterized SQL; metadata only.
6. Export: read only approved records; CSV escaping and spreadsheet formula mitigation.

## ADR-001 — Python standard library

Accepted. A small local application can run on modest hardware without installing web frameworks, Docker, database services or paid APIs. Tradeoff: HTTPServer is a single-worker demonstration server, unsuitable for internet deployment. A production candidate would use an established framework, worker queue, authentication and hardened deployment.

## ADR-002 — Rule baseline over opaque generation

Accepted. Extraction is deterministic, repeatable, offline and easy to inspect. Labels and word scoring reflect only synthetic examples. A future model would need ground-truth evaluation, confidence calibration, safe prompt/data boundaries, and independent approval. OCR is optional and not equivalent to semantic extraction.

## ADR-003 — SQLite and review-first export

Accepted. SQLite simplifies persistence and transactions on a local machine. An update conditioned on revision prevents stale review overwrites; audit events commit with updates. The original upload is not retained. Local metadata contains a SHA-256 hash, never evidence of original preservation or immutable custody.

## ADR-004 — CSV and decimal amounts

Accepted. Decimal avoids binary float amount errors, while normalized decimal strings preserve precision during storage/export. Ambiguous or unknown formats remain issues for human review. Export guards spreadsheet formula prefixes but consumers must still apply their own validation.
