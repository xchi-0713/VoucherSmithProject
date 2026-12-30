"""文本提取：PDF（文本层）、txt/md、docx。扫描件 PDF 返回空字符串，由上层决定是否 OCR。"""
from __future__ import annotations

from pathlib import Path

from .invoice.pdf_text import extract_pdf_text


def extract_text(path: str | Path, filename: str | None = None) -> str:
    path = Path(path)
    suffix = (filename or path.name).lower().rsplit(".", 1)[-1] if "." in (filename or path.name) else ""
    if suffix == "pdf" or (not suffix and path.suffix.lower() == ".pdf"):
        try:
            return extract_pdf_text(path)
        except Exception:
            return ""
    if suffix in ("txt", "md", "markdown", "csv", "json"):
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return ""
    if suffix == "docx":
        try:
            from docx import Document  # type: ignore

            doc = Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except Exception:
            return ""
    return ""
