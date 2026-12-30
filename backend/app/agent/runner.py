"""对话轮次执行：加载状态 → 构建 Agent → 流式产出事件 → 持久化。

每个会话同一时刻只允许一个回复在进行（会话级互斥）。
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator

from agentscope.event import ReplyStartEvent, RequireUserConfirmEvent
from agentscope.message import AssistantMsg, Msg, UserMsg
from agentscope.state import AgentState

from ..db.models import ChatSession, FileRecord, Message, User
from ..db.session import async_session_factory
from .factory import build_agent, new_state

logger = logging.getLogger(__name__)

_locks: dict[int, asyncio.Lock] = {}


class SessionBusyError(RuntimeError):
    """该会话正在生成回复，请等待完成后再发送。"""


def get_lock(session_id: int) -> asyncio.Lock:
    return _locks.setdefault(session_id, asyncio.Lock())


def build_user_message(content: str, files: list[FileRecord]) -> UserMsg:
    """把用户输入与上传文件拼成一条用户消息，文件以 file_id 形式告知 Agent。"""
    parts: list[str] = []
    if content and content.strip():
        parts.append(content.strip())
    for f in files:
        hint = "，请解析发票并生成凭证" if f.original_name.lower().endswith(".pdf") else ""
        parts.append(f"[用户已上传文件] {f.original_name}（file_id={f.id}）{hint}")
    if not parts:
        parts.append("你好")
    return UserMsg(name="user", content="\n".join(parts))


def sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


async def _persist(
    session_id: int,
    *,
    state_json: str,
    assistant: Msg | None,
    pending: RequireUserConfirmEvent | None,
    first_user_text: str | None = None,
) -> None:
    async with async_session_factory()() as db:
        session = await db.get(ChatSession, session_id)
        if session is None:
            return
        session.state_json = state_json
        session.pending_confirm = pending is not None
        session.pending_event_json = pending.model_dump_json() if pending is not None else None
        if assistant is not None:
            db.add(
                Message(
                    session_id=session_id,
                    msg_id=assistant.id,
                    role="assistant",
                    content_json=assistant.model_dump_json(),
                    file_ids=[],
                )
            )
        if first_user_text and session.title == "新对话":
            session.title = first_user_text[:30]
        await db.commit()


async def run_turn(
    session_id: int,
    user: User,
    inputs: Msg | UserMsg,
) -> AsyncIterator[dict]:
    """执行一轮对话，产出可直接序列化为 SSE 的事件字典。"""
    lock = get_lock(session_id)
    if lock.locked():
        raise SessionBusyError("该会话正在生成回复，请稍候")
    async with lock:
        # 1. 加载状态；若 inputs 是新用户消息则先落库
        first_user_text = None
        async with async_session_factory()() as db:
            session = await db.get(ChatSession, session_id)
            if session is None or session.user_id != user.id:
                raise PermissionError("会话不存在或无权访问")
            state = (
                AgentState.model_validate_json(session.state_json)
                if session.state_json
                else new_state(session_id)
            )
            if isinstance(inputs, Msg) and inputs.role == "user":
                db.add(
                    Message(
                        session_id=session_id,
                        msg_id=inputs.id,
                        role="user",
                        content_json=inputs.model_dump_json(),
                        file_ids=list(inputs.metadata.get("file_ids") or []),
                    )
                )
                text = inputs.get_text_content() or ""
                first_user_text = text.split("\n")[0][:30]
                await db.commit()

        # 2. 构建 Agent 并流式执行
        agent = await build_agent(user, state)
        assistant: Msg | None = None
        pending: RequireUserConfirmEvent | None = None
        try:
            async for event in agent.reply_stream(inputs, yield_final_msg=True):
                if isinstance(event, Msg):
                    if event.role == "assistant":
                        assistant = event
                    continue
                if isinstance(event, ReplyStartEvent):
                    assistant = AssistantMsg(name=event.name, content=[], id=event.reply_id)
                elif assistant is not None:
                    assistant.append_event(event)
                if isinstance(event, RequireUserConfirmEvent):
                    pending = event
                yield event.model_dump(mode="json")
            yield {"type": "DONE"}
        except Exception as e:  # noqa: BLE001
            logger.exception("会话 %s 回复出错", session_id)
            yield {"type": "ERROR", "message": f"生成回复时出错：{e}"}
        finally:
            try:
                await _persist(
                    session_id,
                    state_json=agent.state.model_dump_json(),
                    assistant=assistant if (assistant and assistant.content) else None,
                    pending=pending,
                    first_user_text=first_user_text,
                )
            except Exception:  # noqa: BLE001
                logger.exception("会话 %s 状态持久化失败", session_id)


async def build_confirm_event(
    session: ChatSession, reply_id: str, confirmed: bool, tool_call_ids: list[str]
):
    """根据保存的待确认事件和用户决定构造 UserConfirmResultEvent。"""
    from agentscope.event import ConfirmResult, UserConfirmResultEvent

    if not session.pending_event_json:
        return None
    event = RequireUserConfirmEvent.model_validate_json(session.pending_event_json)
    results = []
    for tc in event.tool_calls:
        apply = confirmed if (not tool_call_ids or tc.id in tool_call_ids) else False
        results.append(ConfirmResult(confirmed=apply, tool_call=tc))
    return UserConfirmResultEvent(reply_id=reply_id or event.reply_id, confirm_results=results)
