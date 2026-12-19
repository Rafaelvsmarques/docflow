# JSON API (local)

All requests to 127.0.0.1:8765 or localhost:8765. JSON writers require Content-Type: application/json. There are no CORS grants; other browser origins and untrusted Host headers are rejected. This is not an authentication mechanism.

| Method | Route | Meaning |
|---|---|---|
| GET | /api/documents | Latest 500 document summaries |
| GET | /api/documents/{id} | Full document, source preview and history |
| GET | /api/metrics | Aggregate status counts and average extraction ms |
| POST | /api/documents | JSON object with filename and content_base64; returns 201 |
| PATCH | /api/documents/{id} | Human decision with revision, kind, fields, decision and note |
| GET | /api/export.csv | Approved documents only, UTF-8 CSV |

Review request (replace the revision and fields with the document values):

```json
{
  "revision": 1,
  "kind": "invoice",
  "fields": {
    "reference": "DEMO-INV-001",
    "issuer": "Example Fabrication Ltd (fictional)",
    "issue_date": "2026-12-18",
    "total": "1245.50",
    "currency": "BRL"
  },
  "decision": "approved",
  "note": "Synthetic sample reviewed."
}
```

Supported decisions: approved, rejected (requires note), pending (save draft). A successful review increments revision. A stale revision receives 409. Validation failures are 422, not-found 404, and forbidden origin/Host 403. Input dates are ISO YYYY-MM-DD or DD/MM/YYYY; values are nonnegative decimal strings. Approval requires valid fields for the category; pending or rejected may store unresolved issues.

## Reproduce ingestion without a browser

Run in project root while the server is running in another terminal:

```python
import base64, json, urllib.request
from pathlib import Path

raw = Path("examples/invoice.txt").read_bytes()
body = json.dumps({
    "filename": "invoice.txt",
    "content_base64": base64.b64encode(raw).decode()
}).encode()
req = urllib.request.Request(
    "http://127.0.0.1:8765/api/documents",
    data=body, headers={"Content-Type": "application/json"}
)
with urllib.request.urlopen(req) as result:
    print(json.load(result))
```

Only extracted metadata and a limited preview are persisted. Review payloads are validated on the server, independent of the browser.
