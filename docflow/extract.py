"""Bounded file processing and deterministic, inspectable extraction."""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024
MAX_TEXT = 40_000
FIELDS = ("reference", "issuer", "issue_date", "total", "currency")
KINDS = ("invoice", "contract", "receipt", "other")
CURRENCIES = ("BRL", "USD", "EUR")


class ProcessingError(ValueError):
    """A file or field failed validation."""


def clean_filename(filename: str) -> str:
    if not isinstance(filename, str) or not filename or len(filename) > 180:
        raise ProcessingError("Filename must contain 1–180 characters.")
    if any(c in filename for c in "/\\\x00") or any(ord(c) < 32 for c in filename):
        raise ProcessingError("Filename must not contain paths or control characters.")
    return filename


def _external(cmd: list[str]) -> str:
    """Bound helper output and duration; POSIX process limits are not a full sandbox."""
    import os
    import sys
    import threading

    cap = MAX_TEXT * 4
    if sys.platform.startswith("linux"):
        wrapper = (
            "import os,resource,sys;"
            "resource.setrlimit(resource.RLIMIT_CPU,(15,16));"
            "resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024));"
            "resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024*1024,8*1024*1024));"
            "resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));"
            "os.execv(sys.argv[1],sys.argv[1:])"
        )
        cmd = [sys.executable, "-c", wrapper, *cmd]
    try:
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              stdin=subprocess.DEVNULL, 
                              env={**os.environ, "OMP_THREAD_LIMIT": "1"}) as process:
            chunks: list[bytes] = []
            too_large = threading.Event()
            def collect():
                remaining = cap
                while True:
                    chunk = process.stdout.read(min(8192, remaining + 1))
                    if not chunk:
                        return
                    if len(chunk) > remaining:
                        too_large.set()
                        process.kill()
                        return
                    chunks.append(chunk)
                    remaining -= len(chunk)
            reader = threading.Thread(target=collect, daemon=True)
            reader.start()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired as exc:
                process.kill()
                process.wait()
                reader.join(timeout=2)
                raise ProcessingError("Extraction exceeded its time limit.") from exc
            reader.join(timeout=2)
            if reader.is_alive():
                raise ProcessingError("Extraction output did not finish.")
            if too_large.is_set():
                raise ProcessingError("Extraction output exceeded its limit.")
            if process.returncode:
                raise ProcessingError("Document extraction failed. Check the file.")
            return b"".join(chunks).decode("utf-8", errors="replace")[:MAX_TEXT]
    except OSError as exc:
        raise ProcessingError("Extraction helper is unavailable.") from exc

def read_text(filename: str, raw: bytes) -> tuple[str, str]:
    clean_filename(filename)
    if not raw or len(raw) > MAX_BYTES:
        raise ProcessingError("Upload must contain 1 byte to 2 MiB.")
    suffix = Path(filename).suffix.lower()
    if suffix in (".txt", ".md", ".csv"):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ProcessingError("Text files must be UTF-8.") from exc
        if "\x00" in text:
            raise ProcessingError("Text file contains binary data.")
        return text[:MAX_TEXT], "utf8"
    if suffix == ".pdf":
        if not raw.startswith(b"%PDF-"):
            raise ProcessingError("Invalid PDF signature.")
        executable, command = "pdftotext", ["-f", "1", "-l", "10", "-layout"]
        method = "pdf_text"
    elif suffix in (".png", ".jpg", ".jpeg"):
        valid = raw.startswith(b"\x89PNG\r\n\x1a\n") if suffix == ".png" else raw.startswith(b"\xff\xd8\xff")
        if not valid:
            raise ProcessingError("Invalid image signature.")
        executable, command = "tesseract", []
        method = "ocr"
    else:
        raise ProcessingError("Supported formats: TXT, MD, CSV, PDF, PNG and JPEG.")
    helper = shutil.which(executable)
    if not helper:
        raise ProcessingError(f"Optional helper {executable} is not installed.")
    with tempfile.TemporaryDirectory(prefix="docflow-") as directory:
        path = Path(directory) / f"input{suffix}"
        path.write_bytes(raw)
        if method == "pdf_text":
            text = _external([helper, *command, str(path), "-"])
        else:
            text = _external([helper, str(path), "stdout", "-l", "eng"])
    if not text.strip():
        raise ProcessingError("No text was extracted. Image-only PDFs need preprocessing into images.")
    return text, method


def classify(text: str) -> str:
    normalized = "".join(ch for ch in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(ch))
    words = set(re.findall(r"\b\w+\b", normalized))
    vocab = {
        "invoice": {"invoice", "fatura", "vencimento", "cobranca", "billing", "invoiceid"},
        "contract": {"contract", "contrato", "agreement", "clausula", "vigencia"},
        "receipt": {"receipt", "recibo", "comprovante", "payment", "pagamento"},
    }
    scores = {kind: len(words & terms) for kind, terms in vocab.items()}
    highest = max(scores.values())
    if highest == 0 or sum(value == highest for value in scores.values()) > 1:
        return "other"
    return max(scores, key=scores.get)


def _find(text: str, labels: str) -> str:
    # Um campo vazio não pode consumir o rótulo ou o valor da linha seguinte.
    match = re.search(rf"^[ \t]*(?:{labels})[ \t]*[:#=][ \t]*([^\r\n]+)", text, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip()[:180] if match else ""


def normalize_date(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", value):
        day, month, year = value.split("/")
        value = f"{year}-{month}-{day}"
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ProcessingError("Date must be YYYY-MM-DD or DD/MM/YYYY.")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ProcessingError("Date must be YYYY-MM-DD or DD/MM/YYYY.") from exc


def normalize_total(value: str) -> str:
    value = value.strip().replace(" ", "")
    if not value:
        return ""
    if re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", value):
        pass
    elif re.fullmatch(r"(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]{1,12}),[0-9]{1,2}", value):
        value = value.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{1,2}", value):
        value = value.replace(",", "")
    else:
        raise ProcessingError("Use a nonnegative amount with at most two decimal places.")
    try:
        total = Decimal(value)
        if total >= Decimal("1000000000000"):
            raise ProcessingError("Amount exceeds the supported range.")
        return f"{total:.2f}"
    except InvalidOperation as exc:
        raise ProcessingError("Invalid amount.") from exc


def validate_fields(kind: str, fields: dict, *, strict: bool = False) -> tuple[dict, list[str]]:
    if kind not in KINDS:
        raise ProcessingError("Unknown category.")
    if not isinstance(fields, dict) or set(fields) - set(FIELDS):
        raise ProcessingError("Unexpected review fields.")
    normalized = {}
    for key in FIELDS:
        value = fields.get(key, "")
        if not isinstance(value, str) or len(value) > 180 or any(ord(c) < 32 for c in value):
            raise ProcessingError(f"Invalid field: {key}.")
        normalized[key] = value.strip()
    issues = []
    for key, fn in (("issue_date", normalize_date), ("total", normalize_total)):
        try:
            normalized[key] = fn(normalized[key])
        except ProcessingError as exc:
            issues.append(f"{key}: {exc}")
    if normalized["currency"] and normalized["currency"] not in CURRENCIES:
        issues.append("Currency must be BRL, USD or EUR.")
    required = {"invoice": FIELDS, "receipt": FIELDS, "contract": FIELDS[:3], "other": ("reference",)}[kind]
    for key in required:
        if not normalized[key]:
            issues.append(f"Missing required field: {key}.")
    if strict and issues:
        raise ProcessingError(" ".join(issues))
    return normalized, issues


def process(filename: str, raw: bytes) -> dict:
    text, method = read_text(filename, raw)
    kind = classify(text)
    amount = _find(text, r"total|valor total|amount|valor")
    currency = ""
    # A moeda deve vir de um campo explícito ou símbolo reconhecível; não faça suposições.
    explicit_currency = _find(text, r"currency|moeda").upper()
    for pattern, code in (("R$", "BRL"), ("US$", "USD"), ("€", "EUR"), ("BRL", "BRL"), ("USD", "USD"), ("EUR", "EUR")):
        if amount.startswith(pattern):
            currency = code
            amount = amount[len(pattern):].strip()
            break
    fields = {
        "reference": _find(text, r"invoice(?: id| number)?|reference|referência|referencia|fatura|recibo|contract(?: id)?|contrato|id"),
        "issuer": _find(text, r"issuer|emitente|fornecedor|supplier|empresa|company"),
        "issue_date": _find(text, r"issue date|data de emissão|data de emissao|data|date"),
        "total": amount,
        "currency": explicit_currency or currency,
    }
    fields, issues = validate_fields(kind, fields)
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "method": method, "kind": kind, "fields": fields,
        "issues": issues, "preview": text[:4_000],
    }
