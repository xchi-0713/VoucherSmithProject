"""Agent 层访问 RAG 服务的薄封装，避免 tools 直接依赖 services.rag 细节。"""
from __future__ import annotations

from ..db.session import async_session_factory
from ..services.rag.knowledge import knowledge


async def reindex_rules() -> int:
    """规则文件更新后，把新增 / 变更的文档写入向量库。"""
    if not knowledge.ready:
        return 0
    async with async_session_factory()() as db:
        return await knowledge.index_pending(db)


def middleware():
    return knowledge.middleware()


async def tools() -> list:
    return await knowledge.tools()
