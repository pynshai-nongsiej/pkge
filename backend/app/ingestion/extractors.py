from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.logging import get_logger
from app.nlp.normalize import normalize_text

logger = get_logger(__name__)


class ExtractionError(ValueError):
    pass


@dataclass
class ExtractedFile:
    title: str
    text: str
    metadata: dict = field(default_factory=dict)


def _clean_html(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "iframe", "svg", "form", "nav", "footer", "aside"]):
        tag.decompose()
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    main = soup.find("article") or soup.find("main") or soup.body or soup
    text = main.get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return title, text


def _pdf(data: bytes) -> ExtractedFile:
    if not data.startswith(b"%PDF"):
        raise ExtractionError("File does not look like a valid PDF")
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # noqa: BLE001
                raise ExtractionError("Encrypted PDFs are not supported") from exc
        pages = reader.pages[:200]
        text = "\n\n".join((page.extract_text() or "").strip() for page in pages)
        meta = reader.metadata or {}
        title = str(meta.get("/Title") or "").strip()
        metadata = {
            "pages": len(reader.pages),
            "author": str(meta.get("/Author") or "").strip() or None,
            "producer": str(meta.get("/Producer") or "").strip() or None,
        }
        published = None
        raw_date = meta.get("/CreationDate")
        if raw_date:
            match = re.search(r"D:(\d{4})(\d{2})(\d{2})", str(raw_date))
            if match:
                try:
                    published = datetime(
                        int(match.group(1)), int(match.group(2)), int(match.group(3)),
                        tzinfo=timezone.utc,
                    ).isoformat()
                except ValueError:
                    published = None
        metadata["published_at"] = published
        return ExtractedFile(title=title, text=text, metadata=metadata)
    except ExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"Could not read PDF: {exc}") from exc


def _docx(data: bytes) -> ExtractedFile:
    if not data.startswith(b"PK"):
        raise ExtractionError("File does not look like a valid DOCX document")
    from docx import Document as DocxDocument

    try:
        document = DocxDocument(io.BytesIO(data))
        parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        props = document.core_properties
        metadata = {
            "author": props.author or None,
            "subject": props.subject or None,
            "published_at": props.created.isoformat() if props.created else None,
        }
        return ExtractedFile(title=props.title or "", text="\n\n".join(parts), metadata=metadata)
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"Could not read DOCX: {exc}") from exc


def extract_file(filename: str, data: bytes) -> ExtractedFile:
    extension = Path(filename).suffix.lower()
    if extension not in settings.extension_set:
        allowed = ", ".join(sorted(settings.extension_set))
        raise ExtractionError(f"Unsupported file type '{extension or 'none'}'. Allowed: {allowed}")
    if not data:
        raise ExtractionError("Uploaded file is empty")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise ExtractionError(f"File exceeds the {settings.max_upload_mb} MB limit")

    if extension == ".pdf":
        result = _pdf(data)
    elif extension == ".docx":
        result = _docx(data)
    elif extension in {".html", ".htm"}:
        try:
            html = data.decode("utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            raise ExtractionError("Could not decode HTML") from exc
        title, text = _clean_html(html)
        result = ExtractedFile(title=title, text=text, metadata={"format": "html"})
    else:
        text = data.decode("utf-8", errors="replace")
        title = ""
        if extension in {".md", ".markdown"}:
            match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
            if match:
                title = match.group(1).strip()
        result = ExtractedFile(title=title, text=text, metadata={"format": extension.lstrip(".")})

    result.text = normalize_text(result.text)
    if not result.text:
        raise ExtractionError("No readable text could be extracted from this file")
    if not result.title:
        result.title = Path(filename).stem.replace("_", " ").replace("-", " ").strip() or filename
    return result


def extract_url_text(html: str) -> tuple[str, str]:
    title, text = _clean_html(html)
    return title, normalize_text(text)
