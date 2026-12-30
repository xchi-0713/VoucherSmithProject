"""对话模型构建（DeepSeek）。"""
from __future__ import annotations

from ..settings import get_settings


class ModelNotConfigured(RuntimeError):
    pass


_model = None


def build_chat_model():
    """构建 DeepSeek 对话模型。优先使用 AgentScope 原生 DeepSeekChatModel，
    若当前版本不提供，则退回到 OpenAI 兼容接口（DeepSeek 兼容 OpenAI API）。"""
    global _model
    if _model is not None:
        return _model

    settings = get_settings()
    if not settings.deepseek_api_key:
        raise ModelNotConfigured("未配置 DEEPSEEK_API_KEY，请在 .env 中填写后重启服务")

    try:
        from agentscope.credential import DeepSeekCredential
        from agentscope.model import DeepSeekChatModel

        _model = DeepSeekChatModel(
            credential=DeepSeekCredential(api_key=settings.deepseek_api_key),
            model=settings.deepseek_model,
            stream=True,
        )
    except ImportError:
        from agentscope.credential import OpenAICredential
        from agentscope.model import OpenAIChatModel

        _model = OpenAIChatModel(
            credential=OpenAICredential(
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url or "https://api.deepseek.com",
            ),
            model=settings.deepseek_model,
            stream=True,
        )
    return _model


def model_available() -> bool:
    return bool(get_settings().deepseek_api_key)
