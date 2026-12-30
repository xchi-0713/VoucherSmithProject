"""OCR 兜底（扫描件发票）。

OCR 引擎是可选依赖：未安装或初始化失败时抛出 :class:`OcrUnavailableError`，
上层会提示用户"无法识别文本，请上传带文本层的电子发票 PDF"。

适配两种 API：
- rapidocr 3.x（统一包）：``RapidOCR()`` 返回 ``RapidOCROutput``，文本在 ``.txts``
- rapidocr_onnxruntime 1.x（旧包，不支持 Python 3.13）：返回 ``(rows, elapse)``，
  rows 为 ``[[box, text, score], ...]``

当前环境注意：rapidocr 依赖 cv2，cv2 与 NumPy 2.x 的兼容性取决于安装版本；
不可用时 OCR 自动降级，不影响带文本层的电子发票 PDF。
"""
from __future__ import annotations

import threading
from pathlib import Path

from ...settings import get_settings
from .pdf_text import render_pages


class OcrUnavailableError(RuntimeError):
    pass


_engine = None
_engine_lock = threading.Lock()


def _load_engine():
    errors = []
    for module_name in ("rapidocr", "rapidocr_onnxruntime"):
        try:
            module = __import__(module_name, fromlist=["RapidOCR"])
            return module.RapidOCR()
        except ImportError as e:  # 包不存在
            errors.append(f"{module_name}: {e}")
        except Exception as e:  # 包存在但初始化失败（如 cv2 与 numpy 版本不兼容）
            errors.append(f"{module_name}: 初始化失败 {type(e).__name__}: {e}")
    raise OcrUnavailableError(
        "未安装可用的 OCR 引擎（" + "；".join(errors) + "）。"
        "扫描件发票无法识别，请安装 rapidocr 或上传带文本层的电子发票 PDF。"
    )


def get_engine():
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                _engine = _load_engine()
    return _engine


def is_available() -> bool:
    try:
        get_engine()
        return True
    except OcrUnavailableError:
        return False


def _extract_texts(result) -> list[str]:
    """从 rapidocr 新旧两种返回结构中提取文本行。"""
    texts: list[str] = []
    if result is None:
        return texts
    # rapidocr 3.x：RapidOCROutput，文本在 .txts（Tuple[str]）
    if hasattr(result, "txts"):
        txts = result.txts
        return [str(t) for t in txts] if txts else []
    # 旧版：返回 (rows, elapse)，rows 为 [[box, text, score], ...]
    rows = result[0] if isinstance(result, tuple) else result
    if not rows:
        return texts
    for row in rows:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            texts.append(str(row[1]))
        elif row:
            texts.append(str(row))
    return texts


def ocr_pdf(path: str | Path) -> str:
    """对 PDF 前 N 页做 OCR，返回拼接后的文本。未安装引擎时抛 OcrUnavailableError。"""
    settings = get_settings()
    if not settings.ocr_enabled:
        raise OcrUnavailableError("OCR 已在配置中关闭（OCR_ENABLED=false）")
    engine = get_engine()
    images = render_pages(path, max_pages=settings.ocr_max_pages)
    texts: list[str] = []
    for img in images:
        try:
            result = engine(img)
            texts.extend(_extract_texts(result))
        except Exception:  # noqa: BLE001  # 单页失败不影响其余页
            continue
    return "\n".join(texts)
