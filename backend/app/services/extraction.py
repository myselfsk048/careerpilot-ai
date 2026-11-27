"""Safe text extraction from uploaded resumes (PDF, DOCX, TXT/MD)."""
import io
import re
import zipfile

MAX_PAGES = 25
MAX_CHARS = 60_000


class ExtractionError(ValueError):
    pass


def normalize_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]", "", text)  # invisible characters
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_CHARS]


def extract_text(filename: str, data: bytes) -> str:
    name = (filename or "").lower()
    if not data:
        raise ExtractionError("The uploaded file is empty.")
    if name.endswith(".pdf"):
        if not data.startswith(b"%PDF"):
            raise ExtractionError("File does not look like a valid PDF.")
        text = _pdf(data)
    elif name.endswith(".docx"):
        if not zipfile.is_zipfile(io.BytesIO(data)):
            raise ExtractionError("File does not look like a valid DOCX.")
        text = _docx(data)
    elif name.endswith((".txt", ".md")):
        text = data.decode("utf-8", errors="replace")
    else:
        raise ExtractionError("Unsupported file type. Upload a PDF, DOCX, TXT or MD file.")
    text = normalize_text(text)
    if len(text) < 80:
        raise ExtractionError(
            "Could not read enough text from this file. If it is a scanned image PDF, export a text-based PDF or paste the text instead."
        )
    return text


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("Password-protected PDFs are not supported.")
        return "\n".join((p.extract_text() or "") for p in reader.pages[:MAX_PAGES])
    except ExtractionError:
        raise
    except (PdfReadError, Exception) as exc:  # noqa: BLE001 - pypdf raises many types on corrupt input
        raise ExtractionError(f"Could not parse the PDF: {type(exc).__name__}") from exc


def _docx(data: bytes) -> str:
    from docx import Document

    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"Could not parse the DOCX: {type(exc).__name__}") from exc
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)
