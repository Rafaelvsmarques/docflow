import base64
import csv
import hashlib
import importlib.util
import io
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from docflow.extract import (process, classify, normalize_date, normalize_total,
                             ProcessingError, MAX_BYTES, read_text)
from docflow.store import Store, Conflict, NotFound
from docflow.server import make_server, export_csv

EXAMPLE = (Path(__file__).parents[1] / "examples" / "invoice.txt").read_bytes()

def synthetic_pdf():
    stream = b"BT /F1 12 Tf 40 700 Td (INVOICE) Tj ET"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for index, obj in enumerate(objs, 1):
        offsets.append(len(pdf))
        pdf += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    start = len(pdf)
    pdf += b"xref\n0 6\n0000000000 65535 f \n"
    pdf += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    pdf += f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    return pdf

class ExtractionTests(unittest.TestCase):
    def test_invoice_and_hash(self):
        result = process("invoice.txt", EXAMPLE)
        self.assertEqual(result["kind"], "invoice")
        self.assertEqual(result["fields"]["total"], "1245.50")
        self.assertEqual(result["fields"]["currency"], "BRL")
        self.assertEqual(result["fields"]["issue_date"], "2026-12-18")
        self.assertEqual(result["sha256"], hashlib.sha256(EXAMPLE).hexdigest())
        self.assertEqual(result["issues"], [])
    def test_empty_label_does_not_consume_next_field(self):
        result = process("invoice.txt", b"INVOICE\nInvoice ID:  \nIssuer: Alice\nIssue Date: 2026-12-18\nTotal: BRL 42.00")
        self.assertEqual(result["fields"]["reference"], "")
        self.assertEqual(result["fields"]["issuer"], "Alice")
        self.assertIn("Missing required field: reference.", result["issues"])

    def test_portuguese(self):
        result = process("contract.txt", b"CONTRATO\nReferencia: X\nEmitente: Loja\nData: 29/02/2024")
        self.assertEqual(result["kind"], "contract")
        self.assertEqual(result["fields"]["issue_date"], "2024-02-29")
        self.assertEqual(result["issues"], [])
    def test_unknown_or_ambiguous(self):
        self.assertEqual(classify("Nothing relevant."), "other")
        self.assertEqual(classify("invoice receipt"), "other")
    def test_bad_filename(self):
        for name in ("../invoice.txt", "x\\y.txt", "a\x00.txt", ""):
            with self.subTest(name=name), self.assertRaises(ProcessingError):
                process(name, EXAMPLE)
    def test_size_and_encoding_limits(self):
        for raw in (b"", b"x" * (MAX_BYTES+1), b"\xff", b"hello\x00"):
            with self.subTest(length=len(raw)), self.assertRaises(ProcessingError):
                read_text("bad.txt", raw)
    def test_signature_and_extension(self):
        for name in ("a.pdf", "a.png", "a.jpg", "a.exe"):
            with self.subTest(name=name), self.assertRaises(ProcessingError):
                read_text(name, b"bad")
    def test_dates_and_decimal_validation(self):
        self.assertEqual(normalize_total("2,300.10"), "2300.10")
        self.assertEqual(normalize_total("2.300,10"), "2300.10")
        self.assertEqual(normalize_date("29/02/2024"), "2024-02-29")
        for value in ("-1", "NaN", "2.345", "1e6", "1234567890123"):
            with self.assertRaises(ProcessingError):
                normalize_total(value)
        with self.assertRaises(ProcessingError):
            normalize_date("29/02/2023")
    @unittest.skipUnless(shutil.which("pdftotext"), "optional PDF helper unavailable")
    def test_real_pdf_extraction(self):
        text, method = read_text("synthetic.pdf", synthetic_pdf())
        self.assertIn("INVOICE", text)
        self.assertEqual(method, "pdf_text")


    @unittest.skipUnless(shutil.which("tesseract") and importlib.util.find_spec("PIL"),
                         "optional OCR helper or synthetic image generator unavailable")
    def test_real_ocr(self):
        from PIL import Image, ImageDraw, ImageFont
        image = Image.new("RGB", (640, 160), "white")
        draw = ImageDraw.Draw(image)
        draw.text((30, 35), "INVOICE", font=ImageFont.load_default(size=56), fill="black")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        text, method = read_text("synthetic.png", buffer.getvalue())
        self.assertIn("INVOICE", text.upper())
        self.assertEqual(method, "ocr")


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Store(Path(self.directory.name) / "test.db")
    def test_review_and_export(self):
        doc = self.store.ingest("invoice.txt", EXAMPLE)
        self.assertEqual(doc["status"], "pending")
        self.assertEqual(self.store.metrics()["pending"], 1)
        self.assertEqual(len(list(csv.reader(io.StringIO(export_csv(self.store).decode())))), 1)
        approved = self.store.review(doc["id"], doc["revision"], doc["kind"], doc["fields"], "approved")
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved["revision"], 2)
        self.assertEqual([event["action"] for event in approved["history"]], ["received", "approved"])
        exported = list(csv.DictReader(io.StringIO(export_csv(self.store).decode())))
        self.assertEqual(exported[0]["reference"], "DEMO-INV-001")
        self.assertEqual(self.store.metrics()["approved"], 1)
    def test_validation_and_conflict(self):
        doc = self.store.ingest("incomplete.txt", b"INVOICE\nReference: A")
        with self.assertRaises(ProcessingError):
            self.store.review(doc["id"], 1, doc["kind"], doc["fields"], "approved")
        rejected = self.store.review(doc["id"], 1, doc["kind"], doc["fields"], "rejected", "Missing fields")
        self.assertEqual(rejected["status"], "rejected")
        with self.assertRaises(Conflict):
            self.store.review(doc["id"], 1, doc["kind"], doc["fields"], "pending")
        with self.assertRaises(NotFound):
            self.store.get(9999)
    def test_export_formula_and_required_rejection_reason(self):
        doc = self.store.ingest("invoice.txt", EXAMPLE)
        with self.assertRaises(ProcessingError):
            self.store.review(doc["id"], 1, doc["kind"], doc["fields"], "rejected")
        doc["fields"]["issuer"] = "=1+1"
        self.store.review(doc["id"], 1, doc["kind"], doc["fields"], "approved")
        rows = list(csv.DictReader(io.StringIO(export_csv(self.store).decode())))
        self.assertEqual(rows[0]["issuer"], "'=1+1")
    def test_restart_persistence(self):
        doc = self.store.ingest("test.txt", EXAMPLE)
        new_store = Store(self.store.path)
        self.assertEqual(new_store.get(doc["id"])["sha256"], doc["sha256"])
        self.assertEqual(len(new_store.list()), 1)


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.server = make_server(Store(Path(cls.directory.name) / "http.db"), port=0)
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()
        cls.directory.cleanup()
    def fetch(self, path, data=None, method="GET", headers=None):
        payload = None if data is None else json.dumps(data).encode()
        request = Request(self.url+path, data=payload, method=method,
                          headers={"Content-Type":"application/json", **(headers or {})})
        with urlopen(request, timeout=3) as response:
            return response.status, response.headers, response.read()
    def test_full_http_flow(self):
        status, _, raw = self.fetch("/api/documents",
                {"filename":"demo.txt", "content_base64":base64.b64encode(EXAMPLE).decode()}, "POST")
        self.assertEqual(status, 201)
        doc = json.loads(raw)
        path = f"/api/documents/{doc['id']}"
        payload = {key: doc[key] for key in ("revision", "kind", "fields")}
        payload.update(decision="approved", note="Synthetic test.")
        status, _, raw = self.fetch(path, payload, "PATCH")
        self.assertEqual(json.loads(raw)["status"], "approved")
        with self.assertRaises(HTTPError) as exc:
            self.fetch(path, payload, "PATCH")
        self.assertEqual(exc.exception.code, 409)
        status, headers, raw = self.fetch("/api/export.csv")
        self.assertEqual(status, 200)
        self.assertIn(b"DEMO-INV-001", raw)
        self.assertIn("attachment", headers["Content-Disposition"])
    def test_static_assets_and_security_headers(self):
        _, headers, raw = self.fetch("/")
        self.assertIn(b"Document processing", raw)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for path in ("/style.css", "/app.js"):
            self.assertEqual(self.fetch(path)[0], 200)
        for header in ({"Host":"evil.test"}, {"Origin":"http://evil.test"}):
            with self.assertRaises(HTTPError) as exc:
                self.fetch("/api/documents", {}, "POST", header)
            self.assertEqual(exc.exception.code, 403)
    def test_malformed_requests(self):
        cases = [
            ("/api/documents", {"filename":"demo.txt","content_base64":"!"}, "POST", {}, 422),
            ("/api/documents", {}, "POST", {"Content-Type":"text/plain"}, 422),
            ("/api/documents/999999999", None, "GET", {}, 404),
            ("/../../README.md", None, "GET", {}, 404)
        ]
        for path, data, method, headers, status in cases:
            with self.subTest(path=path), self.assertRaises(HTTPError) as exc:
                self.fetch(path,data,method,headers)
            self.assertEqual(exc.exception.code, status)

if __name__ == "__main__":
    unittest.main()
