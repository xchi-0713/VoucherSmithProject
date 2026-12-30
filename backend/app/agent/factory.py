"""Agent 工厂：按会话构建 Agent（模型 + Toolkit + 中间件 + 状态）。"""
from __future__ import annotations

from agentscope.agent import Agent, ReActConfig
from agentscope.state import AgentState

from ..db.models import User
from ..db.session import async_session_factory
from ..services.rag.knowledge import knowledge
from ..services.rules.rule_service import get_accounts_map, get_active_rules, leaf_accounts_text, rules_prompt_text
from ..settings import get_settings
from .model import build_chat_model
from .system_prompt import build_system_prompt
from .toolkit import RULE_ADMIN_GROUP, build_toolkit

AGENT_NAME = "VoucherSmith"


async def build_system_prompt_from_db() -> str:
    async with async_session_factory()() as db:
        rules = await get_active_rules(db)
        accounts = await get_accounts_map(db)
    return build_system_prompt(rules_prompt_text(rules), leaf_accounts_text(accounts))


def new_state(session_id: int) -> AgentState:
    """新建会话状态；session_id 用数据库会话 id，工具据此解析当前用户。"""
    return AgentState(session_id=str(session_id))


async def build_agent(user: User, state: AgentState) -> Agent:
    settings = get_settings()
    await knowledge.initialize()
    extra_tools = await knowledge.tools()
    toolkit = build_toolkit(user.role, extra_tools)
    if user.role == "premium":
        state.tool_context.activated_groups = [RULE_ADMIN_GROUP]

    middlewares = []
    mw = knowledge.middleware()
    if mw is not None:
        middlewares.append(mw)

    return Agent(
        name=AGENT_NAME,
        system_prompt=await build_system_prompt_from_db(),
        model=build_chat_model(),
        toolkit=toolkit,
        middlewares=middlewares or None,
        state=state,
        react_config=ReActConfig(max_iters=settings.agent_max_iters),
    )
