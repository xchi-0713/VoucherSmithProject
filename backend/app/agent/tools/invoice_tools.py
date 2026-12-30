"""发票工具：parse_invoice。"""

from __future__ import annotations

from agentscope.state import AgentState

from ...db.models import FileKind, FileRecord, Invoice
from ...db.session import async_session_factory
from ...services.invoice.extract import extract_invoice_fields, get_invoice_text
from ...services.invoice.validate import validate_invoice, items_text
from ...services.rules.rule_service import get_active_rules, match_rules_by_keywords
from .context import error, resolve_context


def _invoice_summary(inv: Invoice) -> dict:
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "invoice_type": inv.invoice_type,
        "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else None,
        "seller_name": inv.seller_name,
        "buyer_name": inv.buyer_name,
        "buyer_type": inv.buyer_type,
        "amount": str(inv.amount),
        "tax_amount": str(inv.tax_amount),
        "total_amount": str(inv.total_amount),
        "tax_rate": str(inv.tax_rate) if inv.tax_rate is not None else None,
        "status": inv.status,
        "issues": list(inv.issues or []),
        "voucher_id": inv.voucher_id,
        "file_id": inv.file_id,
        "created_at": inv.created_at.isoformat() if inv.created_at else None,
    }


async def parse_invoice(file_id: int, _agent_state: AgentState) -> dict:
    """解析用户上传的发票 PDF：提取字段、做金额校验与查重、保存发票记录，并返回匹配到的业务规则。
    当用户上传发票时必须先调用此工具，再根据返回的 status 决定是否生成凭证。

    Args:
        file_id: 文件 ID（用户消息中以 file_id=数字 给出）
    """
    _, user_id = await resolve_context(_agent_state)

    async with async_session_factory()() as db:
        f = await db.get(FileRecord, file_id)
        if f is None or f.user_id != user_id:
            return error(f"文件 {file_id} 不存在或无权访问")

        text = await get_invoice_text(f)
        if not text.strip():
            f.kind = FileKind.invoice.value
            await db.commit()
            return error(
                "无法从该 PDF 中识别出文本（可能是扫描件且 OCR 未启用）。请上传带文本层的电子发票 PDF。"
            )

        data = await extract_invoice_fields(text)
        validation = validate_invoice(data)

        # 查重：同用户下发票号码相同，或文件哈希相同
        from sqlalchemy import or_, select

        conds = [Invoice.user_id == user_id]
        if data.invoice_number:
            conds.append(Invoice.invoice_number == data.invoice_number)
        if f.file_hash:
            conds.append(Invoice.file_hash == f.file_hash)
        dup = (await db.execute(select(Invoice).where(or_(*conds)).order_by(Invoice.id))).scalars().first()

        f.kind = FileKind.invoice.value
        await db.commit()

        data_dump = data.model_dump()
        if dup is not None:
            voucher = None
            if dup.voucher_id is not None:
                from ...db.models import Voucher

                voucher = await db.get(Voucher, dup.voucher_id)
            return {
                "status": "duplicate",
                "invoice": data_dump,
                "issues": validation.issues_as_dicts(),
                "existing": _invoice_summary(dup),
                "existing_voucher_no": voucher.voucher_no if voucher else None,
                "existing_voucher_link": f"/vouchers/{voucher.id}" if voucher else None,
                "message": f"该发票已于 {dup.created_at:%Y-%m-%d %H:%M} 上传过（发票号 {dup.invoice_number}），不会重复生成凭证。",
            }

        inv = Invoice(
            user_id=user_id,
            file_id=f.id,
            invoice_number=data.invoice_number or None,
            invoice_type=data.invoice_type,
            invoice_code=data.invoice_code,
            seller_name=data.seller_name,
            seller_tax_no=data.seller_tax_no,
            buyer_name=data.buyer_name,
            buyer_tax_no=data.buyer_tax_no,
            buyer_type=data.buyer_type,
            invoice_date=None,
            amount=float(data.amount or 0),
            tax_amount=float(data.tax_amount or 0),
            total_amount=float(data.total_amount or 0),
            items=[i.model_dump() for i in data.items],
            status=validation.status,
            issues=validation.issues_as_dicts(),
            raw_text=text[:60000],
            file_hash=f.file_hash,
        )
        from ...services.invoice.validate import parse_date, parse_tax_rate

        inv.invoice_date = parse_date(data.invoice_date)
        inv.tax_rate = float(parse_tax_rate(data.tax_rate)) if parse_tax_rate(data.tax_rate) is not None else None
        db.add(inv)
        await db.commit()
        await db.refresh(inv)

        rules = await get_active_rules(db)
        match_text = items_text(data) + " " + data.seller_name
        matched = match_rules_by_keywords(rules, match_text)
        return {
            "status": validation.status,
            "invoice": _invoice_summary(inv),
            "items": data_dump.get("items", []),
            "issues": validation.issues_as_dicts(),
            "matched_rules": [
                {
                    "code": r.code,
                    "name": r.name,
                    "keywords": list(r.keywords or []),
                    "entries": list(r.entries or []),
                    "tax_note": r.tax_note,
                    "basis": r.basis,
                    "description": r.description,
                    "hit_keywords": hits,
                }
                for r, hits in matched[:3]
            ],
        }
