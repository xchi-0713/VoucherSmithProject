"""数据库引擎与会话。

- ``init_engine(url)``：应用启动或测试时初始化引擎（默认读 settings 的 MySQL 地址）
- ``async_session_factory()``：Agent 工具内部（脱离 FastAPI 依赖注入）获取会话
- ``get_db()``：FastAPI 路由依赖
"""
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from ..settings import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def init_engine(url: str | None = None, echo: bool | None = None) -> AsyncEngine:
    """创建全局引擎。重复调用会先释放旧引擎。"""
    global _engine, _session_factory
    if _engine is not None:
        import asyncio

        try:
            asyncio.get_running_loop().create_task(_engine.dispose())
        except RuntimeError:
            pass
    settings = get_settings()
    _engine = create_async_engine(
        url or settings.mysql_url,
        echo=settings.mysql_echo if echo is None else echo,
        pool_pre_ping=True,
    )
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_engine() -> AsyncEngine:
    if _engine is None:
        init_engine()
        assert _engine is not None
    return _engine


def async_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        init_engine()
        assert _session_factory is not None
    return _session_factory


async def get_db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory()() as session:
        yield session
