"""Toolkit 组装：所有工具统一定义一次，这里只负责注册、权限与分组。

- basic 组（始终激活）：发票解析、读文件、凭证增改删、RAG 检索
- rule_admin 组（仅高级用户）：导入规则（需用户确认）
"""
from __future__ import annotations

from agentscope.permission import PermissionBehavior, PermissionDecision
from agentscope.tool import FunctionTool, Toolkit, ToolGroup

from .tools.file_tools import read_file
from .tools.invoice_tools import parse_invoice
from .tools.rule_tools import import_rules
from .tools.voucher_tools import create_voucher, update_voucher, void_voucher

RULE_ADMIN_GROUP = "rule_admin"

ALLOW = PermissionDecision(
    behavior=PermissionBehavior.ALLOW,
    message="VoucherSmith 业务工具：读写当前用户的发票与凭证",
)
ASK = PermissionDecision(
    behavior=PermissionBehavior.ASK,
    message="导入业务规则会替换系统的凭证生成规则，请确认是否继续",
)


def _function_tool(func, *, ask: bool = False, read_only: bool = False) -> FunctionTool:
    return FunctionTool(
        func,
        is_state_injected=True,
        is_read_only=read_only,
        permission=ASK if ask else ALLOW,
    )


def basic_tools(extra: list | None = None) -> list:
    tools = [
        _function_tool(parse_invoice),
        _function_tool(read_file, read_only=True),
        _function_tool(create_voucher),
        _function_tool(update_voucher),
        _function_tool(void_voucher),
    ]
    tools.extend(_force_allow(extra or []))
    return tools


def _force_allow(tools: list) -> list:
    """第三方（如 RAGMiddleware）提供的工具默认可能需要确认，这里统一放行为只读检索。"""
    for t in tools:
        try:
            t.is_read_only = True
        except Exception:  # noqa: BLE001
            pass
    return tools


def build_toolkit(user_role: str, extra_tools: list | None = None) -> Toolkit:
    groups = []
    if user_role == "premium":
        groups.append(
            ToolGroup(
                name=RULE_ADMIN_GROUP,
                description="业务规则的导入与替换（仅高级用户）",
                instructions="调用 import_rules 前先用 read_file 读取规则文件，并在 change_summary 中清楚说明将替换/新增的规则。",
                tools=[_function_tool(import_rules, ask=True)],
            )
        )
    return Toolkit(tools=basic_tools(extra_tools), tool_groups=groups or None)
