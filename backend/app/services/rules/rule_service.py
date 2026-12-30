"""规则与科目表服务。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.models import Account, Rule


async def get_active_rules(db: AsyncSession) -> list[Rule]:
    result = await db.execute(select(Rule).where(Rule.is_active.is_(True)).order_by(Rule.code))
    return list(result.scalars().all())


async def get_accounts_map(db: AsyncSession) -> dict[str, Account]:
    result = await db.execute(select(Account))
    return {a.code: a for a in result.scalars().all()}


def leaf_accounts_text(accounts: dict[str, Account]) -> str:
    """末级科目清单（给系统提示用）。"""
    rows = [f"{a.code} {a.name}" for a in accounts.values() if a.is_leaf and a.is_active]
    return "\n".join(sorted(rows))


def rules_prompt_text(rules: list[Rule]) -> str:
    """把规则渲染成系统提示中的紧凑表格。"""
    parts = []
    for r in rules:
        entries = "；".join(
            f"{'借' if e.get('side') == 'debit' else '贷'} {e.get('account_code')} {e.get('account_name')}"
            f"（{'价税合计' if e.get('amount') == 'total' else '不含税金额' if e.get('amount') == 'amount' else '税额'}）"
            for e in (r.entries or [])
        )
        kws = "、".join(r.keywords or []) if r.keywords else "（无关键词，兜底规则）"
        parts.append(
            f"- {r.code} {r.name}：适用：{r.conditions} 关键词：{kws}。分录：{entries}。"
            f"税务提示：{r.tax_note}"
            + (f" 可选处理：{r.description}" if r.description else "")
        )
    return "\n".join(parts)


def match_rules_by_keywords(rules: list[Rule], text: str) -> list[tuple[Rule, list[str]]]:
    """关键词匹配，返回 (规则, 命中关键词) 列表，按命中数降序。"""
    if not text:
        return []
    hits: list[tuple[Rule, list[str]]] = []
    for r in rules:
        matched = [kw for kw in (r.keywords or []) if kw and kw in text]
        if matched:
            hits.append((r, matched))
    hits.sort(key=lambda x: -len(x[1]))
    return hits
