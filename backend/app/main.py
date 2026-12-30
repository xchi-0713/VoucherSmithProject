"""FastAPI 入口。

开发：``uvicorn app.main:app --reload --port 8000``（在 backend/ 目录下）
生产：构建前端后由本服务托管 frontend/dist 静态文件。
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles

from .agent.model import model_available
from .api import auth, chat, files, sessions, vouchers
from .db.init_db import init_db
from .db.session import get_engine
from .services.rag.knowledge import knowledge
from .settings import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("vouchersmith")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    engine = get_engine()
    await init_db(engine)
    if not model_available():
        logger.warning("未配置 DEEPSEEK_API_KEY，对话功能不可用；请在 .env 中填写后重启")
    ready = await knowledge.initialize()
    if ready:
        from .db.session import async_session_factory

        async with async_session_factory()() as db:
            n = await knowledge.index_pending(db)
            if n:
                logger.info("已为 %d 篇文档建立向量索引", n)
    else:
        logger.warning("RAG 未启用：%s（规则仍通过系统提示生效）", knowledge.disabled_reason)
    yield
    await knowledge.close()
    await engine.dispose()


app = FastAPI(title="VoucherSmith API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(chat.router)
app.include_router(files.router)
app.include_router(vouchers.router)
app.include_router(vouchers.accounts_router)


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "model_configured": model_available(),
        "rag_enabled": knowledge.ready,
    }

@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css",
    )

# 生产环境：托管前端构建产物（存在时才挂载）
_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="frontend")
