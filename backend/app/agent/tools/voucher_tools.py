"""凭证工具：create_voucher / update_voucher / void_voucher。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from agentscope.state import AgentState

from ...db.models import Invoice, Voucher, VoucherStatus
from ...db.session import async_session_factory
from ...services.invoice.validate import parse_date
from ...services.voucher.voucher_service import (
    VoucherValidationError,
    update_voucher,
    void_voucher,
    voucher_to_dict,
)
from .context import VoucherLineInput, error, resolve_context


async def create_voucher(
    invoice_id: int,
    lines: list[VoucherLineInput],
    rule_codes: list[str],
    summary: str = "",
    remark: str = "",
    _agent_state: AgentState = None,
) -> dict:
    """根据已解析的发票创建记账凭证。工具会校验借贷平衡、科目是否为末级、合计是否等于发票价税合计；
    校验不通过时返回 error 和具体原因，请修正 lines 后重试。仅当 parse_invoice 的 status 为 valid 或 warning 时才能调用。

    Args:
        invoice_id: parse_invoice 返回的发票 id
        lines: 凭证分录，每行只能填借方或贷方之一
        rule_codes: 本次使用的业务规则编号列表，如 ["R01"]
        summary: 凭证摘要（为空时自动生成）
        remark: 备注（可空）
    """
    _, user_id = await resolve_context(_agent_state)
    async with async_session_factory()() as db:
        invoice = await db.get(Invoice, invoice_id)
        if invoice is None or invoice.user_id != user_id:
            return error(f"发票 {invoice_id} 不存在或无权访问")
        if invoice.status in ("invalid", "duplicate"):
            return error(f"发票状态为 {invoice.status}，不能生成凭证")
        if invoice.voucher_id is not None:
            existing = await db.get(Voucher, invoice.voucher_id)
            if existing is not None and existing.status == VoucherStatus.active.value:
                return {
                    "status": "exists",
                    "message": f"该发票已生成凭证 {existing.voucher_no}，请勿重复创建。如需调整请使用 update_voucher。",
                    "voucher": voucher_to_dict(existing),
                    "link": f"/vouchers/{existing.id}",
                }

        raw_lines = [line.model_dump() for line in lines]
        # 合计必须等于发票价税合计
        total = Decimal(str(invoice.total_amount))
        debit_sum = sum((Decimal(str(line.debit)) for line in lines), Decimal("0"))
        credit_sum = sum((Decimal(str(line.credit)) for line in lines), Decimal("0"))
        if debit_sum != total or credit_sum != total:
            return error(
                f"分录借方合计 {debit_sum}、贷方合计 {credit_sum}，与发票价税合计 {total} 不一致，请调整金额后重试。"
            )

        vdate = invoice.invoice_date or date.today()
        auto_summary = summary.strip() or f"报销{invoice.buyer_name}{vdate:%Y年%m月}费用"
        try:
            v = await _create(db, user_id=user_id, invoice=invoice, vdate=vdate,
                              summary=auto_summary, raw_lines=raw_lines, rule_codes=rule_codes, remark=remark)
        except VoucherValidationError as e:
            return error("凭证校验失败：" + "；".join(e.errors))
        return {"status": "ok", "voucher": voucher_to_dict(v), "link": f"/vouchers/{v.id}"}


async def _create(db, *, user_id, invoice, vdate, summary, raw_lines, rule_codes, remark):
    from ...services.voucher.voucher_service import create_voucher as _svc

    return await _svc(
        db, user_id=user_id, voucher_date=vdate, summary=summary, raw_lines=raw_lines,
        source="agent", invoice_id=invoice.id, rule_codes=rule_codes, remark=remark,
    )


async def update_voucher(
    voucher_id: int,
    lines: list[VoucherLineInput] | None = None,
    summary: str | None = None,
    remark: str | None = None,
    _agent_state: AgentState = None,
) -> dict:
    """修改一张未作废的凭证（修改分录 / 摘要 / 备注）。借贷不平时返回具体错误，请修正后重试。

    Args:
        voucher_id: 凭证 id
        lines: 新的分录列表（不传则不改分录）
        summary: 新摘要（不传则不改）
        remark: 新备注（不传则不改）
    """
    _, user_id = await resolve_context(_agent_state)
    async with async_session_factory()() as db:
        v = await db.get(Voucher, voucher_id)
        if v is None or v.user_id != user_id:
            return error(f"凭证 {voucher_id} 不存在或无权访问")
        try:
            v = await update_voucher(
                db, v, summary=summary,
                raw_lines=[line.model_dump() for line in lines] if lines is not None else None,
                remark=remark,
            )
        except VoucherValidationError as e:
            return error("凭证校验失败：" + "；".join(e.errors))
        return {"status": "ok", "voucher": voucher_to_dict(v), "link": f"/vouchers/{v.id}"}


async def void_voucher(voucher_id: int, reason: str, _agent_state: AgentState = None) -> dict:
    """作废一张凭证（软删除，保留记录）。已作废的凭证不能再次作废。

    Args:
        voucher_id: 凭证 id
        reason: 作废原因，如：录入错误 / 重复报销
    """
    _, user_id = await resolve_context(_agent_state)
    async with async_session_factory()() as db:
        v = await db.get(Voucher, voucher_id)
        if v is None or v.user_id != user_id:
            return error(f"凭证 {voucher_id} 不存在或无权访问")
        try:
            v = await void_voucher(db, v, reason)
        except VoucherValidationError as e:
            return error("；".join(e.errors))
        return {"status": "ok", "voucher": voucher_to_dict(v), "link": f"/vouchers/{v.id}"}
