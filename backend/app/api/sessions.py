"""会话与历史消息接口。所有接口按 X-User-Id 校验归属。"""
import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.deps import CurrentUserId, ensure_session_owner
from ..db.models import ChatSession, FileRecord, Message
from ..db.session import get_db
from ..schemas import MessageInfo, SessionCreate, SessionInfo

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _session_info(s: ChatSession) -> SessionInfo:
    return SessionInfo(
        id=s.id,
        title=s.title,
        pending_confirm=bool(s.pending_confirm),
        created_at=s.created_at.isoformat() if s.created_at else None,
        updated_at=s.updated_at.isoformat() if s.updated_at else None,
    )


@router.post("", response_model=SessionInfo)
async def create_session(body: SessionCreate, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    session = ChatSession(user_id=user_id, title=(body.title or "新对话").strip()[:128] or "新对话")
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return _session_info(session)


@router.get("", response_model=list[SessionInfo])
async def list_sessions(user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(ChatSession)
            .where(ChatSession.user_id == user_id)
            .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        )
    ).scalars().all()
    return [_session_info(s) for s in rows]


@router.get("/{session_id}", response_model=SessionInfo)
async def get_session(session_id: int, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    return _session_info(await ensure_session_owner(db, session_id, user_id))


@router.get("/{session_id}/messages", response_model=list[MessageInfo])
async def list_messages(session_id: int, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    session = await ensure_session_owner(db, session_id, user_id)
    rows = (
        await db.execute(select(Message).where(Message.session_id == session.id).order_by(Message.id))
    ).scalars().all()
    return [
        MessageInfo(
            id=m.id,
            msg_id=m.msg_id,
            role=m.role,
            content=json.loads(m.content_json).get("content", []),
            file_ids=list(m.file_ids or []),
            created_at=m.created_at.isoformat() if m.created_at else None,
        )
        for m in rows
    ]


@router.delete("/{session_id}")
async def delete_session(session_id: int, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    """删除会话及其消息。会话中上传过的文件只解除与该会话的关联、不删除——
    文件可能已被发票 / 凭证引用，凭证属于财务记录，不应随对话一起消失。"""
    session = await ensure_session_owner(db, session_id, user_id)
    await db.execute(
        update(FileRecord).where(FileRecord.session_id == session.id).values(session_id=None)
    )
    await db.delete(session)  # messages 由 ORM cascade 一并删除
    await db.commit()
    return {"ok": True}


@router.patch("/{session_id}", response_model=SessionInfo)
async def rename_session(
    session_id: int, body: SessionCreate, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)
):
    session = await ensure_session_owner(db, session_id, user_id)
    if body.title:
        session.title = body.title.strip()[:128]
    await db.commit()
    await db.refresh(session)
    return _session_info(session)
