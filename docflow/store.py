"""SQLite persistence, optimistic revision checks and review history."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing

from .extract import ProcessingError, process, validate_fields

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

class Conflict(ProcessingError):
    pass

class NotFound(LookupError):
    pass

class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with closing(self.connect()) as connection, connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY, filename TEXT NOT NULL, sha256 TEXT NOT NULL,
                    method TEXT NOT NULL, kind TEXT NOT NULL, fields TEXT NOT NULL,
                    issues TEXT NOT NULL, preview TEXT NOT NULL, status TEXT NOT NULL,
                    received_at TEXT NOT NULL, updated_at TEXT NOT NULL, duration_ms REAL NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id),
                    action TEXT NOT NULL, occurred_at TEXT NOT NULL, note TEXT NOT NULL
                );
            """)

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def decode(row):
        result = dict(row)
        result["fields"] = json.loads(result["fields"])
        result["issues"] = json.loads(result["issues"])
        return result

    def ingest(self, filename: str, raw: bytes) -> dict:
        from time import perf_counter
        started = perf_counter()
        data = process(filename, raw)
        elapsed = round((perf_counter() - started) * 1000, 2)
        timestamp = utc_now()
        with closing(self.connect()) as conn, conn:
            cursor = conn.execute("""
                INSERT INTO documents(filename,sha256,method,kind,fields,issues,preview,status,
                                      received_at,updated_at,duration_ms)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)
            """, (filename, data["sha256"], data["method"], data["kind"], json.dumps(data["fields"]),
                  json.dumps(data["issues"]), data["preview"], "pending", timestamp, timestamp, elapsed))
            doc_id = cursor.lastrowid
            conn.execute("INSERT INTO events(document_id,action,occurred_at,note) VALUES(?,?,?,?)",
                         (doc_id, "received", timestamp, f"Extraction via {data['method']}; {len(data['issues'])} issue(s)."))
        return self.get(doc_id)

    def get(self, doc_id: int) -> dict:
        with closing(self.connect()) as conn:
            row = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            if row is None:
                raise NotFound("Document not found.")
            doc = self.decode(row)
            doc["history"] = [dict(event) for event in conn.execute(
                "SELECT action, occurred_at, note FROM events WHERE document_id=? ORDER BY id", (doc_id,))]
            return doc

    def list(self) -> list[dict]:
        with closing(self.connect()) as conn:
            return [self.decode(row) for row in conn.execute("""
                SELECT id, filename, sha256, method, kind, fields, issues, status, received_at,
                       updated_at, duration_ms, revision FROM documents ORDER BY id DESC LIMIT 500
            """)]

    def review(self, doc_id: int, revision: int, kind: str, fields: dict, decision: str, note: str = "") -> dict:
        if type(revision) is not int or revision < 1:
            raise ProcessingError("Review requires a positive integer revision.")
        if decision not in ("approved", "rejected", "pending"):
            raise ProcessingError("Unknown review decision.")
        if not isinstance(note, str) or len(note) > 500 or (decision == "rejected" and not note.strip()):
            raise ProcessingError("Rejection requires a reason; notes are limited to 500 characters.")
        fields, issues = validate_fields(kind, fields, strict=decision == "approved")
        timestamp = utc_now()
        with closing(self.connect()) as conn, conn:
            cursor = conn.execute("""
                UPDATE documents SET kind=?, fields=?, issues=?, status=?, updated_at=?, revision=revision+1
                WHERE id=? AND revision=?
            """, (kind, json.dumps(fields), json.dumps(issues), decision, timestamp, doc_id, revision))
            if cursor.rowcount != 1:
                if conn.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone() is None:
                    raise NotFound("Document not found.")
                raise Conflict("Document changed since it was loaded. Reload before reviewing.")
            conn.execute("INSERT INTO events(document_id,action,occurred_at,note) VALUES(?,?,?,?)",
                         (doc_id, decision, timestamp, note))
        return self.get(doc_id)

    def metrics(self) -> dict:
        with closing(self.connect()) as conn:
            row = conn.execute("""
                SELECT COUNT(*) AS total, SUM(status='pending') AS pending,
                    SUM(status='approved') AS approved, SUM(status='rejected') AS rejected,
                    AVG(duration_ms) AS avg_ms FROM documents
            """).fetchone()
            return {key: value or 0 for key, value in dict(row).items()}

    def approved(self) -> list[dict]:
        with closing(self.connect()) as conn:
            return [self.decode(row) for row in conn.execute(
                "SELECT * FROM documents WHERE status='approved' ORDER BY id")]
