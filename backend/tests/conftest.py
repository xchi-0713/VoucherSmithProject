"""共享 fixture：内存 SQLite + 种子数据。"""
from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.base import Base
from app.db.init_db import seed
from app.db.session import init_engine
from app.settings import get_settings


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = init_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """每个测试用独立事务，结束回滚，互不污染。"""
    async with AsyncSession(engine) as session:
        await seed(session)
        yield session
        await session.rollback()


@pytest.fixture(autouse=True)
def _settings(tmp_path):
    settings = get_settings()
    settings.upload_dir = tmp_path / "uploads"
    settings.data_dir = tmp_path / "data"
    settings.ensure_dirs()
    yield
