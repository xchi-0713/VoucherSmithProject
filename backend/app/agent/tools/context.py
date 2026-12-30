"""工具共用的上下文解析与输入模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field

from ...db.models import ChatSession
from ...db.session import async_session_factory


class ToolContextError(RuntimeError):
    pass


async def resolve_context(agent_state) -> tuple[int, int]:
    """从注入的 AgentState 解析 (session_id, user_id)。

    创建会话时把 ``AgentState.session_id`` 设为数据库会话 id 的字符串形式。
    """
    raw = getattr(agent_state, "session_id", None)
    try:
        session_id = int(raw)
    except (TypeError, ValueError):
        raise ToolContextError("无法识别当前会话，请刷新页面后重试") from None
    async with async_session_factory()() as db:
        session = await db.get(ChatSession, session_id)
        if session is None:
            raise ToolContextError("会话不存在或已被删除")
        return session_id, session.user_id


def error(message: str) -> dict:
    return {"status": "error", "error": message}


class VoucherLineInput(BaseModel):
    """凭证分录行。"""

    summary: str = Field(description="摘要，如：报销差旅住宿费")
    account_code: str = Field(description="会计科目编码，必须使用末级科目，如 660201")
    debit: str = Field(default="0", description="借方金额，字符串两位小数；无则填 0")
    credit: str = Field(default="0", description="贷方金额，字符串两位小数；无则填 0")


class RuleEntryInput(BaseModel):
    """规则的分录模板行。"""

    side: str = Field(description="debit 或 credit")
    account_code: str = Field(description="会计科目编码")
    account_name: str = Field(description="会计科目名称")
    amount: str = Field(default="total", description="取价方式：total 价税合计 / amount 不含税金额 / tax 税额")
    note: str = Field(default="", description="说明")


class RuleInput(BaseModel):
    """一条业务规则。"""

    code: str = Field(description="规则编号，如 R03；替换已有规则时使用相同编号")
    name: str = Field(description="规则名称")
    keywords: list[str] = Field(default_factory=list, description="发票货物或劳务名称的关键词")
    conditions: str = Field(default="", description="适用条件")
    entries: list[RuleEntryInput] = Field(default_factory=list, description="标准分录模板")
    tax_note: str = Field(default="", description="增值税 / 企业所得税处理要点")
    basis: str = Field(default="", description="政策依据")
    description: str = Field(default="", description="可选处理说明")
