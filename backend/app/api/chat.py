"""对话接口：发送消息（SSE）、确认工具调用（SSE）。"""
from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..agent.model import ModelNotConfigured
from ..agent.runner import SessionBusyError, build_confirm_event, build_user_message, run_turn, sse
from ..core.deps import CurrentUser, ensure_session_owner
from ..db.models import FileRecord
from ..db.session import get_db
from ..schemas import ChatRequest, ConfirmRequest

router = APIRouter(prefix="/api/chat", tags=["chat"])

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


async def _load_files(db: AsyncSession, user_id: int, file_ids: list[int]) -> list[FileRecord]:
    if not file_ids:
        return []
    rows = (await db.execute(select(FileRecord).where(FileRecord.id.in_(file_ids)))).scalars().all()
    by_id = {f.id: f for f in rows}
    files = []
    for fid in file_ids:
        f = by_id.get(fid)
        if f is None or f.user_id != user_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"文件 {fid} 不存在或无权访问")
        files.append(f)
    return files


async def _stream(gen: AsyncIterator[dict]) -> AsyncIterator[str]:
    try:
        async for payload in gen:
            yield sse(payload)
    except SessionBusyError as e:
        yield sse({"type": "ERROR", "code": "BUSY", "message": str(e)})
    except PermissionError as e:
        yield sse({"type": "ERROR", "code": "FORBIDDEN", "message": str(e)})
    except ModelNotConfigured as e:
        yield sse({"type": "ERROR", "code": "MODEL_NOT_CONFIGURED", "message": str(e)})
    except Exception as e:  # noqa: BLE001  # 生成器内部异常也要反馈给前端
        yield sse({"type": "ERROR", "code": "INTERNAL", "message": f"服务内部错误：{e}"})


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: int,
    body: ChatRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    session = await ensure_session_owner(db, session_id, user.id)
    if session.pending_confirm:
        raise HTTPException(status.HTTP_409_CONFLICT, "当前有待确认的操作，请先确认或取消")
    files = await _load_files(db, user.id, body.file_ids)
    if not body.content.strip() and not files:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "消息内容不能为空")

    user_msg = build_user_message(body.content, files)
    user_msg.metadata["file_ids"] = [f.id for f in files]
    db.expunge_all()  # 释放行锁 / 避免在流式期间持有会话
    return StreamingResponse(_stream(run_turn(session_id, user, user_msg)), media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/sessions/{session_id}/confirm")
async def confirm_tool_call(
    session_id: int,
    body: ConfirmRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    session = await ensure_session_owner(db, session_id, user.id)
    if not session.pending_confirm or not session.pending_event_json:
        raise HTTPException(status.HTTP_409_CONFLICT, "当前没有待确认的操作")
    event = await build_confirm_event(session, body.reply_id, body.confirmed, body.tool_call_ids)
    if event is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "待确认事件已失效")
    db.expunge_all()
    return StreamingResponse(_stream(run_turn(session_id, user, event)), media_type="text/event-stream", headers=SSE_HEADERS)
