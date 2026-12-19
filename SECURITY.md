# Security / Segurança

This is an offline learning prototype. Do not expose it on the internet or use real client, judicial, medical or other confidential documents irrespective of file format.

## Threat model

| Risk | Mitigation in MVP | Residual risk |
|---|---|---|
| Path traversal | Disallow slashes and control characters in filename; temp paths generated locally; fixed static-file route map | OS-level file access remains trusted |
| Misleading filename or oversized file | Extension allowlist, signature checks PDF/image, max 2 MiB | Header checks are not malware screening; compressed formats may expand |
| Parser vulnerabilities | Optional helpers without shell, temp directory, 20-second timeout, PDF first 10 pages | No process sandbox, resource/memory cap, antivirus or security audit; use only trusted synthetic input |
| SQL injection | Parameterized queries | DB file itself is not encrypted |
| Stored XSS | Browser uses textContent, CSP, no inline scripts | Real browser penetration tests not performed |
| Cross-origin writes | JSON type, loopback bind, Origin and Host checks, no CORS | Local clients can access all documents; no authentication |
| Spreadsheet formula injection | Prefix potentially dangerous cells with apostrophe | Spreadsheet behavior varies; review import options |
| Concurrent review | Revision-conditioned atomic update and audit insert in same transaction | Audit is local and mutable by anyone with DB-level access |
| Data leakage | No external API; never retain original file, cap stored preview | Extracted metadata and previews may still be sensitive; manual deletion of test DB is necessary |

Do not commit runtime databases, secrets, private evidence or sample files containing personal information. Report security issues privately to the repository owner through authorized channels; do not include sensitive data in an issue. For production deployment, require established server framework, authentication and authorization, encrypted storage, parser isolation, file scanning, data retention, tested backup/restoration, access/audit monitoring and legal review.
