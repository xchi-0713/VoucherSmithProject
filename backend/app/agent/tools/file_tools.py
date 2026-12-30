"""文件工具：read_file。"""
from __future__ import annotations

from agentscope.state import AgentState

from ...db.models import FileRecord
from ...db.session import async_session_factory
from ...services.text_extract import extract_text
from .context import error, resolve_context

MAX_CHARS = 12000


async def read_file(file_id: int, _agent_state: AgentState = None) -> dict:
    """读取用户上传文件的文本内容（用于判断是否为业务规则文件、回答关于文件的问题）。
    发票文件请优先使用 parse_invoice。

    Args:
        file_id: 文件 ID（用户消息中以 file_id=数字 给出）
    """
    _, user_id = await resolve_context(_agent_state)
    async with async_session_factory()() as db:
        f = await db.get(FileRecord, file_id)
        if f is None or f.user_id != user_id:
            return error(f"文件 {file_id} 不存在或无权访问")
        text = f.extracted_text or ""
        if not text.strip():
            text = extract_text(f.stored_path, f.original_name)
            f.extracted_text = text
            await db.commit()
        if not text.strip():
            return {
                "status": "ok",
                "filename": f.original_name,
                "text": "",
                "note": "文件中没有可提取的文本（可能是扫描件 PDF）。发票类文件请使用 parse_invoice。",
            }
        truncated = len(text) > MAX_CHARS
        return {
            "status": "ok",
            "filename": f.original_name,
            "text": text[:MAX_CHARS],
            "truncated": truncated,
            "chars": len(text),
        }
