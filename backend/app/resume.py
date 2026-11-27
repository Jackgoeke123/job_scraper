"""Resume loading and text extraction.

Supports .docx (read directly from the OOXML zip, no third-party dependency),
.pdf (via pypdf), and plain text.
"""
from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path

_TAG = re.compile(r"<[^>]+>")


def _from_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8", "replace")
    # Paragraph and tab boundaries carry meaning; everything else is markup.
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "  ", xml)
    return html.unescape(_TAG.sub("", xml))


def _from_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text(path: str | Path) -> str:
    """Read a resume file and return its plain text."""
    path = Path(path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Resume not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".docx":
        text = _from_docx(path)
    elif suffix == ".pdf":
        text = _from_pdf(path)
    elif suffix in (".txt", ".md", ".rtf"):
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported resume format '{suffix}'. Use .docx, .pdf, or .txt")

    text = text.replace("\xa0", " ").replace("’", "'")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    if len(text.strip()) < 100:
        raise ValueError(f"Could not extract readable text from {path.name}")
    return text.strip()
