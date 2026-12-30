"""PDF 文本层提取与页面渲染（pypdfium2，无需外部依赖）。"""
from __future__ import annotations

import io
from pathlib import Path

import pypdfium2 as pdfium


def extract_pdf_text(path: str | Path) -> str:
    """提取 PDF 全部页面的文本层。扫描件返回的文本几乎为空。"""
    pdf = pdfium.PdfDocument(str(path))
    try:
        pages = []
        for i in range(len(pdf)):
            page = pdf[i]
            text_page = page.get_textpage()
            try:
                pages.append(text_page.get_text_range())
            finally:
                text_page.close()
                page.close()
        return "\n".join(pages)
    finally:
        pdf.close()


def page_count(path: str | Path) -> int:
    pdf = pdfium.PdfDocument(str(path))
    try:
        return len(pdf)
    finally:
        pdf.close()


def render_pages(path: str | Path, max_pages: int = 3, scale: float = 2.0) -> list:
    """把前 max_pages 页渲染成图像，供 OCR 使用。

    返回值类型取决于环境：优先 numpy 数组（rapidocr 可直接识别），
    其次 Pillow Image，最后退化为 PNG 字节。
    """
    pdf = pdfium.PdfDocument(str(path))
    images: list = []
    try:
        for i in range(min(len(pdf), max_pages)):
            page = pdf[i]
            bitmap = page.render(scale=scale)
            try:
                try:
                    import numpy as np  # noqa: F401

                    images.append(bitmap.to_numpy())
                    continue
                except Exception:
                    pass
                try:
                    pil = bitmap.to_pil()
                    images.append(pil)
                    continue
                except Exception:
                    pass
                buf = io.BytesIO()
                bitmap.to_pil().save(buf, format="PNG")
                images.append(buf.getvalue())
            finally:
                bitmap.close()
                page.close()
    finally:
        pdf.close()
    return images
