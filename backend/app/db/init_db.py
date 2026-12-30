"""建表 + 写入种子数据。

应用启动时调用 ``init_db()``（幂等：已存在的数据不会重复写入）。
也可以手动执行：``python -m app.db.init_db``
"""
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from ..core.password import hash_password
from ..seed_data.accounts import ACCOUNTS
from ..seed_data.business_rules import BUSINESS_RULES
from ..seed_data.knowledge_docs import KNOWLEDGE_DOCS
from .base import Base
from .models import Account, KnowledgeDoc, Rule, User
from . import models  # noqa: F401  确保所有模型已注册到 metadata

logger = logging.getLogger(__name__)

# 预置账号（demo 用，可在 .env 之外直接改这里）
SEED_USERS = [
    {"username": "demo", "password": "demo123", "full_name": "演示用户", "role": "user"},
    {"username": "premium", "password": "premium123", "full_name": "高级用户", "role": "premium"},
]


async def create_tables(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed(db: AsyncSession) -> None:
    # ----- 用户 -----
    user_count = await db.scalar(select(func.count()).select_from(User))
    if not user_count:
        for u in SEED_USERS:
            db.add(
                User(
                    username=u["username"],
                    password_hash=hash_password(u["password"]),
                    full_name=u["full_name"],
                    role=u["role"],
                )
            )
        await db.commit()
        logger.info("已创建预置账号：%s", ", ".join(u["username"] for u in SEED_USERS))

    # ----- 科目表 -----
    account_count = await db.scalar(select(func.count()).select_from(Account))
    if not account_count:
        for a in ACCOUNTS:
            db.add(
                Account(
                    code=a["code"],
                    name=a["name"],
                    category=a["category"],
                    direction=a["direction"],
                    parent_code=a.get("parent"),
                    is_leaf=a.get("leaf", True),
                )
            )
        await db.commit()
        logger.info("已写入 %d 个会计科目", len(ACCOUNTS))

    # ----- 业务规则 -----
    rule_count = await db.scalar(select(func.count()).select_from(Rule))
    if not rule_count:
        for r in BUSINESS_RULES:
            db.add(
                Rule(
                    code=r["code"],
                    name=r["name"],
                    keywords=r["keywords"],
                    conditions=r["conditions"],
                    entries=r["entries"],
                    tax_note=r["tax_note"],
                    basis=r["basis"],
                    description=r.get("alt_note", ""),
                    source="builtin",
                )
            )
        await db.commit()
        logger.info("已写入 %d 条业务规则", len(BUSINESS_RULES))

    # ----- 知识文档 -----
    doc_count = await db.scalar(select(func.count()).select_from(KnowledgeDoc))
    if not doc_count:
        for d in KNOWLEDGE_DOCS:
            db.add(
                KnowledgeDoc(
                    title=d["title"],
                    doc_type=d["doc_type"],
                    content=d["content"],
                    source="builtin",
                )
            )
        await db.commit()
        logger.info("已写入 %d 篇知识文档", len(KNOWLEDGE_DOCS))


async def init_db(engine: AsyncEngine | None = None) -> None:
    from .session import get_engine

    engine = engine or get_engine()
    await create_tables(engine)
    async with AsyncSession(engine) as db:
        await seed(db)


if __name__ == "__main__":
    import asyncio

    from .session import init_engine
    from ..settings import get_settings

    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    settings.ensure_dirs()

    async def _main() -> None:
        await init_db(init_engine())

    asyncio.run(_main())
