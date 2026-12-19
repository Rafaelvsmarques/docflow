# Interview and learning guide / Guia de entrevista

Target roles: junior backend developer, technical support/integration analyst, requirements analyst, workflow automation analyst. Present this as an **AI-assisted learning prototype**.

## Explain the implementation

1. Walk through POST /api/documents: size and JSON → Base64 decode → file type validation → extraction → category/field validation → SQLite insert + event.
2. Why no language model? A deterministic baseline is lower risk, inspectable, offline and easy to test. The classifier may fail on unseen layouts; a human confirms results.
3. Why record SHA-256? To compare content identity, not to demonstrate chain of custody, authenticity or legal validity. No original upload is stored.
4. Why Decimal? Currency values require precise decimal handling and explicit normalization; float introduces binary rounding effects.
5. Why a revision field? It protects against one review overwriting changes based on stale data. HTTP 409 tells the caller to reload.
6. Why transaction? Review state and event should persist together or roll back together. SQLite makes local development simple.
7. Why approved-only export? The reviewer is a business control, not an automatic extraction confidence score.
8. Why not deploy as-is? No auth, sandbox, production audit, resource quotas, retention or multi-user isolation.

## Practical exercises (do yourself)

- Extend the label parser with an additional synthetic invoice field and tests.
- Run the missing-date receipt; inspect validation errors, add the missing date, approve, export.
- Send a stale revision via the API and verify 409; explain what happened.
- Create a bad signature file and confirm rejection; do not download untrusted files.
- Add a feature for a user-defined currency; validate acceptance, error path and export.
- Create ground truth for ten synthetic documents; compare extracted and corrected field values.
- Explain how you would add authentication without overclaiming existing controls.

## Truthful résumé phrase (after reviewing and validating yourself)

PT: Protótipo de automação documental desenvolvido com apoio de IA, utilizando Python, SQLite e API local para extração por regras, validação, revisão humana e exportação de registros aprovados.

EN: AI-assisted document automation prototype using Python, SQLite and a local API for rule-based extraction, validation, human review and approved-record export.
