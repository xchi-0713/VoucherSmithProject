"""RAG 封装：基于 AgentScope 的 KnowledgeBase + 本地向量库。

- embedding 未配置时（``embedding.is_configured()`` 为 False）整个模块自动停用，不影响其他功能
- 向量库为本地文件 ``<DATA_DIR>/vectors.db``（MilvusLite），首次使用自动创建
- 文档来源：``knowledge_docs`` 表（内置知识文档 + 用户上传的规则文件）
"""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select

from ...db.models import KnowledgeDoc
from ...settings import get_settings
from . import embedding as embedding_cfg

logger = logging.getLogger(__name__)


class KnowledgeService:
    def __init__(self) -> None:
        self._store: Any = None
        self._kb: Any = None
        self._middleware: Any = None
        self._ready = False
        self._failed_reason: str | None = None

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def disabled_reason(self) -> str | None:
        return self._failed_reason

    async def initialize(self) -> bool:
        """打开向量库并创建 KnowledgeBase。返回是否可用。"""
        if self._ready:
            return True
        if not embedding_cfg.is_configured():
            self._failed_reason = "embedding 未配置（app/services/rag/embedding.py）"
            return False
        try:
            from agentscope.middleware import RAGMiddleware
            from agentscope.rag import KnowledgeBase, MilvusLiteStore

            settings = get_settings()
            settings.ensure_dirs()
            self._store = MilvusLiteStore(uri=str(settings.vector_db_path))
            await self._store.__aenter__()
            self._kb = KnowledgeBase(
                name="vouchersmith",
                description="会计凭证业务规则、税务处理与报销知识",
                embedding_model=embedding_cfg.get_embedding_model(),
                vector_store=self._store,
                collection="vouchersmith_docs",
            )
            self._middleware = RAGMiddleware(
                knowledge_bases=[self._kb],
                parameters=RAGMiddleware.Parameters(mode="agentic", top_k=settings.rag_top_k),
            )
            self._ready = True
            self._failed_reason = None
            logger.info("RAG 已启用，向量库：%s", settings.vector_db_path)
            return True
        except Exception as e:  # noqa: BLE001
            self._failed_reason = f"向量库初始化失败：{e}"
            logger.warning("RAG 未启用：%s", self._failed_reason)
            return False

    def middleware(self):
        return self._middleware if self._ready else None

    async def tools(self) -> list:
        """agentic 模式下的 search_knowledge 工具。"""
        if not self._ready:
            return []
        try:
            return list(await self._middleware.list_tools())
        except Exception as e:  # noqa: BLE001
            logger.warning("获取 RAG 工具失败：%s", e)
            return []

    async def close(self) -> None:
        if self._store is not None:
            try:
                await self._store.__aexit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
        self._store = None
        self._kb = None
        self._middleware = None
        self._ready = False

    # ---------- 索引 ----------
    async def _chunk(self, title: str, content: str):
        from agentscope.rag import ApproxTokenChunker, TextParser

        parser = TextParser()
        sections = await parser.parse(file=content.encode("utf-8"), filename=f"{title}.md")
        chunker = ApproxTokenChunker(parameters=ApproxTokenChunker.Parameters(chunk_size=512, overlap=64))
        return await chunker.chunk(sections)

    async def index_doc(self, doc: KnowledgeDoc) -> str | None:
        """把一篇文档写入向量库，返回 document_id。"""
        if not self._ready:
            return None
        if doc.document_id:
            await self.delete_doc(doc.document_id)
        chunks = await self._chunk(doc.title, doc.content)
        document_id = await self._kb.insert_document(
            chunks, document_metadata={"title": doc.title, "doc_type": doc.doc_type, "source": doc.source},
        )
        return document_id

    async def delete_doc(self, document_id: str) -> None:
        if not self._ready:
            return
        try:
            await self._kb.delete_document(document_id)
        except Exception as e:  # noqa: BLE001
            logger.warning("删除向量文档失败 %s：%s", document_id, e)

    async def index_pending(self, db) -> int:
        """为尚未入库的活跃文档建立索引，返回处理数量。"""
        if not self._ready:
            return 0
        rows = (
            await db.execute(
                select(KnowledgeDoc).where(KnowledgeDoc.is_active.is_(True), KnowledgeDoc.document_id.is_(None))
            )
        ).scalars().all()
        count = 0
        for doc in rows:
            try:
                doc.document_id = await self.index_doc(doc)
                count += 1
            except Exception as e:  # noqa: BLE001
                logger.warning("索引文档「%s」失败：%s", doc.title, e)
        await db.commit()
        return count

    async def search(self, query: str, top_k: int | None = None):
        if not self._ready:
            return []
        return await self._kb.search(queries=[query], top_k=top_k or get_settings().rag_top_k)


knowledge = KnowledgeService()
