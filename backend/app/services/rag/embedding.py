"""Embedding 实现（阿里云百炼，OpenAI 兼容接口）。

已实测验证：百炼工作空间的 compatible-mode 端点是 OpenAI 兼容接口，
直接复用 agentscope 的 ``OpenAIEmbeddingModel`` + ``OpenAICredential``
（支持自定义 base_url）；``DashScopeEmbeddingModel`` 走 DashScope 原生 SDK
协议，与工作空间 compatible-mode 端点不兼容，不要使用。
批处理与重试由框架基类提供。
"""
from __future__ import annotations

from ...settings import get_settings

# text-embedding-v3 支持的维度：64/128/256/512/768/1024，必须与向量库集合维度一致
DIMENSIONS = 1024


def is_configured() -> bool:
    settings = get_settings()
    return bool(settings.embedding_api_key and settings.embedding_base_url)


def get_dimensions() -> int:
    return DIMENSIONS


def get_embedding_model():
    """返回 agentscope 兼容的 embedding 模型实例；未配置时返回 None。"""
    if not is_configured():
        return None
    from agentscope.credential import OpenAICredential
    from agentscope.embedding import OpenAIEmbeddingModel

    settings = get_settings()
    return OpenAIEmbeddingModel(
        credential=OpenAICredential(
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
        ),
        model=settings.embedding_model,
        dimensions=DIMENSIONS,
        pass_dimensions=True,
    )


async def embed(texts: list[str]) -> list[list[float]]:
    """直接调用 embedding 模型（自检 / 调试用）。"""
    model = get_embedding_model()
    if model is None:
        raise RuntimeError("embedding 未配置（embedding_api_key / embedding_base_url）")
    response = await model(texts)
    return [list(e) for e in response.embeddings]
