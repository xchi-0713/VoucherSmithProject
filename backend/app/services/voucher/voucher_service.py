"""凭证服务：分录校验、取号、落库、修改、作废。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.models import Account, Counter, Invoice, Voucher, VoucherLine, VoucherStatus
from ..rules.rule_service import get_accounts_map

ZERO = Decimal("0.00")


class VoucherValidationError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("；".join(errors))


@dataclass
class LineIn:
    summary: str
    account_code: str
    debit: Decimal = ZERO
    credit: Decimal = ZERO


def _to_amount(value) -> Decimal:
    if value is None or value == "":
        return ZERO
    return Decimal(str(value)).quantize(ZERO)


def normalize_lines(raw_lines: list[dict]) -> list[LineIn]:
    """把工具 / 接口传入的 dict 列表转成 LineIn。"""
    lines: list[LineIn] = []
    for i, item in enumerate(raw_lines, start=1):
        if not isinstance(item, dict):
            raise VoucherValidationError([f"第 {i} 行格式错误"])
        code = str(item.get("account_code", "")).strip()
        if not code:
            raise VoucherValidationError([f"第 {i} 行缺少科目编码 account_code"])
        lines.append(
            LineIn(
                summary=str(item.get("summary", "")).strip(),
                account_code=code,
                debit=_to_amount(item.get("debit")),
                credit=_to_amount(item.get("credit")),
            )
        )
    return lines


def validate_lines(lines: list[LineIn], accounts: dict[str, Account]) -> None:
    """借贷平衡、科目存在且为末级、每行仅一侧有值。不通过抛 VoucherValidationError。"""
    errors: list[str] = []
    if len(lines) < 2:
        errors.append("凭证至少需要两行分录")
    total_debit = ZERO
    total_credit = ZERO
    for i, line in enumerate(lines, start=1):
        account = accounts.get(line.account_code)
        if account is None:
            errors.append(f"第 {i} 行科目 {line.account_code} 不存在")
        elif not account.is_leaf:
            errors.append(f"第 {i} 行科目 {line.account_code} {account.name} 不是末级科目，不能直接记账")
        elif not account.is_active:
            errors.append(f"第 {i} 行科目 {line.account_code} 已停用")
        if line.debit < 0 or line.credit < 0:
            errors.append(f"第 {i} 行金额不能为负数")
        if line.debit > 0 and line.credit > 0:
            errors.append(f"第 {i} 行借贷双方不能同时有金额")
        if line.debit == 0 and line.credit == 0:
            errors.append(f"第 {i} 行金额为 0")
        total_debit += line.debit
        total_credit += line.credit
    if total_debit == 0 and not errors:
        errors.append("凭证金额不能为 0")
    if total_debit != total_credit:
        errors.append(f"借贷不平：借方合计 {total_debit}，贷方合计 {total_credit}，差额 {total_debit - total_credit}")
    if errors:
        raise VoucherValidationError(errors)


async def next_voucher_no(db: AsyncSession, year: int) -> str:
    """按年度取号：记-2026-0001。行锁保证并发下不重号。"""
    name = f"voucher-{year}"
    counter = (
        await db.execute(select(Counter).where(Counter.name == name).with_for_update())
    ).scalar_one_or_none()
    if counter is None:
        counter = Counter(name=name, value=1)
        db.add(counter)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            # 另一请求已创建：重试一次（重新开启事务后由调用方 commit）
            counter = (
                await db.execute(select(Counter).where(Counter.name == name).with_for_update())
            ).scalar_one_or_none()
            if counter is None:
                raise
            counter.value += 1
    else:
        counter.value += 1
    return f"记-{year}-{counter.value:04d}"


async def create_voucher(
    db: AsyncSession,
    *,
    user_id: int,
    voucher_date: date,
    summary: str,
    raw_lines: list[dict],
    source: str = "agent",
    invoice_id: int | None = None,
    rule_codes: list[str] | None = None,
    remark: str | None = None,
) -> Voucher:
    accounts = await get_accounts_map(db)
    lines = normalize_lines(raw_lines)
    validate_lines(lines, accounts)

    voucher = Voucher(
        user_id=user_id,
        voucher_no="",  # 占位，取号后填
        voucher_date=voucher_date,
        summary=summary.strip()[:255],
        source=source,
        status=VoucherStatus.active.value,
        remark=remark,
        rule_codes=rule_codes or [],
    )
    db.add(voucher)
    await db.flush()  # 拿到 id

    voucher.voucher_no = await next_voucher_no(db, voucher_date.year)
    for idx, line in enumerate(lines, start=1):
        account = accounts[line.account_code]
        db.add(
            VoucherLine(
                voucher_id=voucher.id,
                line_no=idx,
                summary=line.summary or voucher.summary,
                account_code=line.account_code,
                account_name=account.name,
                debit=line.debit,
                credit=line.credit,
            )
        )
    # 发票关联：外键在 invoices.voucher_id 上
    if invoice_id is not None:
        invoice = await db.get(Invoice, invoice_id)
        if invoice is not None:
            invoice.voucher_id = voucher.id
    await db.commit()
    await db.refresh(voucher)
    return voucher


async def update_voucher(
    db: AsyncSession,
    voucher: Voucher,
    *,
    summary: str | None = None,
    raw_lines: list[dict] | None = None,
    remark: str | None = None,
) -> Voucher:
    if voucher.status == VoucherStatus.void:
        raise VoucherValidationError(["已作废的凭证不能修改"])
    accounts = await get_accounts_map(db)
    if summary is not None:
        voucher.summary = summary.strip()[:255]
    if remark is not None:
        voucher.remark = remark
    if raw_lines is not None:
        lines = normalize_lines(raw_lines)
        validate_lines(lines, accounts)
        voucher.lines.clear()
        await db.flush()
        for idx, line in enumerate(lines, start=1):
            account = accounts[line.account_code]
            db.add(
                VoucherLine(
                    voucher_id=voucher.id,
                    line_no=idx,
                    summary=line.summary or voucher.summary,
                    account_code=line.account_code,
                    account_name=account.name,
                    debit=line.debit,
                    credit=line.credit,
                )
            )
    await db.commit()
    await db.refresh(voucher)
    return voucher


async def void_voucher(db: AsyncSession, voucher: Voucher, reason: str) -> Voucher:
    if voucher.status == VoucherStatus.void:
        raise VoucherValidationError(["凭证已经作废"])
    voucher.status = VoucherStatus.void.value
    voucher.void_reason = reason.strip()[:255]
    if voucher.invoice is not None:
        voucher.invoice.voucher_id = None
    await db.commit()
    await db.refresh(voucher)
    return voucher


def voucher_to_dict(v: Voucher) -> dict:
    """凭证 → 前端 / 工具返回用的字典。金额序列化为字符串。"""
    return {
        "id": v.id,
        "voucher_no": v.voucher_no,
        "voucher_date": v.voucher_date.isoformat() if v.voucher_date else None,
        "summary": v.summary,
        "status": v.status,
        "source": v.source,
        "rule_codes": v.rule_codes or [],
        "remark": v.remark,
        "void_reason": v.void_reason,
        "invoice_id": v.invoice.id if v.invoice is not None else None,
        "total": str(sum((line.debit for line in v.lines), ZERO)),
        "lines": [
            {
                "line_no": line.line_no,
                "summary": line.summary,
                "account_code": line.account_code,
                "account_name": line.account_name,
                "debit": str(line.debit),
                "credit": str(line.credit),
            }
            for line in v.lines
        ],
        "link": f"/vouchers/{v.id}",
    }
