"""全局配置。

所有需要你填写的值（API Key、数据库账号密码等）都放在项目根目录的 ``.env`` 里，
参考 ``.env.example`` 复制一份即可。本文件只负责把 ``.env`` 读成类型化的 Settings。
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # 优先读项目根目录的 .env，其次 backend/.env
        env_file=(PROJECT_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---------- DeepSeek 对话模型 ----------
    deepseek_api_key: str = "sk-f830698f75d84ef798cc4f01e9312367"
    deepseek_model: str = "deepseek-v4-pro"
    deepseek_base_url: str | None = None

    #百炼embedding模型
    embedding_api_key: str = "sk-ws-H.XXDYLHY.aZNN.MEUCIEmTUO1cfOcI37JkYIsTbMzQY_vgxctdaNiHBeBEJxqpAiEA5YfcOkAArUKwNSL0oiH5Mei2C0Ig1WhQ-uW4CvxEqaM"
    embedding_model: str = "text-embedding-v3"
    embedding_base_url: str = "https://ws-p1asd0tv48gfvfqg.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"

    # ---------- MySQL 8.0 ----------
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "Dtt123456"
    mysql_db: str = "vouchersmith"
    mysql_echo: bool = False

    # ---------- 存储 ----------
    upload_dir: Path = PROJECT_ROOT / "backend" / "uploads"
    data_dir: Path = PROJECT_ROOT / "backend" / "data"

    # ---------- 发票解析 ----------
    ocr_enabled: bool = True
    # PDF 文本层字符数低于该阈值时认为是扫描件，走 OCR
    ocr_text_threshold: int = 50
    # 单张发票 OCR 最多处理的页数
    ocr_max_pages: int = 3

    # ---------- Agent ----------
    agent_max_iters: int = 20
    # 向量检索 top_k
    rag_top_k: int = 5
    # 上传文件大小上限（MB）
    max_upload_mb: int = 20

    # ---------- 会话 ----------
    # 系统提示中最多携带多少条历史规则（防止过长）
    state_history_limit: int = 200

    @property
    def mysql_url(self) -> str:
        return (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}?charset=utf8mb4"
        )

    @property
    def vector_db_path(self) -> Path:
        return self.data_dir / "vectors.db"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def ensure_dirs(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
