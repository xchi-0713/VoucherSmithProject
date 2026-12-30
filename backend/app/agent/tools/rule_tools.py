"""规则工具：import_rules（需用户确认，仅高级用户）。"""
from __future__ import annotations

from agentscope.state import AgentState

from ...db.models import FileKind, FileRecord, KnowledgeDoc, Rule, User
from ...db.session import async_session_factory
from ...services.rules.rule_service import get_active_rules
from .context import RuleInput, error, resolve_context


async def import_rules(
    file_id: int,
    change_summary: str,
    rules: list[RuleInput],
    _agent_state: AgentState = None,
) -> dict:
    """用用户上传的文件替换 / 新增业务规则。调用前系统会让用户确认；用户确认后才会真正修改。
    只能由高级用户使用。同编号的规则会被覆盖（版本号 +1），新编号的规则会被新增。

    Args:
        file_id: 规则文件 ID
        change_summary: 给用户看的变更说明，列出将替换和新增哪些规则
        rules: 从文件中整理出的规则列表
    """
    session_id, user_id = await resolve_context(_agent_state)
    async with async_session_factory()() as db:
        user = await db.get(User, user_id)
        if user is None or user.role != "premium":
            return error("只有高级用户可以导入业务规则")
        f = await db.get(FileRecord, file_id)
        if f is None or f.user_id != user_id:
            return error(f"文件 {file_id} 不存在或无权访问")
        if not rules:
            return error("没有可导入的规则")

        existing = {r.code: r for r in await get_active_rules(db)}
        replaced, added = [], []
        for item in rules:
            data = item.model_dump()
            data["entries"] = [e.model_dump() for e in item.entries]
            row = existing.get(item.code)
            if row is None:
                row = Rule(code=item.code, source="uploaded", version=1, is_active=True)
                db.add(row)
                added.append(f"{item.code} {item.name}")
            else:
                row.version = (row.version or 1) + 1
                row.source = "uploaded"
                replaced.append(f"{item.code} {item.name}（原：{row.name}）")
            for k in ("name", "keywords", "conditions", "entries", "tax_note", "basis", "description"):
                setattr(row, k, data.get(k))
        f.kind = FileKind.rule.value

        doc = KnowledgeDoc(
            title=f.original_name, doc_type="rule", content=f.extracted_text or "",
            source="uploaded", file_id=f.id, uploaded_by=user_id,
        )
        db.add(doc)
        await db.commit()

    # 更新向量库（失败不影响规则生效）
    index_note = ""
    try:
        from ..rag_client import reindex_rules

        await reindex_rules()
    except Exception as e:  # noqa: BLE001
        index_note = f"（向量库更新失败：{e}）"

    return {
        "status": "ok",
        "replaced": replaced,
        "added": added,
        "message": f"已替换 {len(replaced)} 条、新增 {len(added)} 条规则。{index_note}",
    }
