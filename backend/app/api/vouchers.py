"""凭证接口：列表（分页/筛选）、详情、新增、修改、作废（软删除）。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.deps import CurrentUserId, ensure_owner
from ..db.models import Account, Voucher
from ..db.session import get_db
from ..schemas import AccountOut, VoucherCreate, VoucherOut, VoucherPage, VoucherUpdate, VoucherVoid
from ..services.voucher.voucher_service import (
    VoucherValidationError,
    create_voucher,
    update_voucher,
    void_voucher,
)

router = APIRouter(prefix="/api/vouchers", tags=["vouchers"])


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"日期格式错误：{s}，应为 YYYY-MM-DD") from None


def _out(v: Voucher) -> VoucherOut:
    total = sum((Decimal(str(line.debit)) for line in v.lines), Decimal("0"))
    return VoucherOut(
        id=v.id,
        voucher_no=v.voucher_no,
        voucher_date=v.voucher_date.isoformat() if v.voucher_date else None,
        summary=v.summary,
        status=v.status,
        source=v.source,
        rule_codes=list(v.rule_codes or []),
        remark=v.remark,
        void_reason=v.void_reason,
        invoice_id=v.invoice.id if v.invoice is not None else None,
        total=f"{total:.2f}",
        lines=[
            {
                "line_no": line.line_no,
                "summary": line.summary,
                "account_code": line.account_code,
                "account_name": line.account_name,
                "debit": f"{Decimal(str(line.debit)):.2f}",
                "credit": f"{Decimal(str(line.credit)):.2f}",
            }
            for line in v.lines
        ],
        created_at=v.created_at.isoformat() if v.created_at else None,
        updated_at=v.updated_at.isoformat() if v.updated_at else None,
    )


async def _load_owned(db: AsyncSession, voucher_id: int, user_id: int) -> Voucher:
    v = await db.get(Voucher, voucher_id)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "凭证不存在")
    ensure_owner(v.user_id, user_id, "凭证")
    return v


@router.get("", response_model=VoucherPage)
async def list_vouchers(
    user_id: CurrentUserId,
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=200),
    status_: str | None = Query(None, alias="status"),
    keyword: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
):
    conds = [Voucher.user_id == user_id]
    if status_:
        conds.append(Voucher.status == status_)
    if keyword:
        like = f"%{keyword}%"
        conds.append(or_(Voucher.voucher_no.like(like), Voucher.summary.like(like)))
    if d := _parse_date(date_from):
        conds.append(Voucher.voucher_date >= d)
    if d := _parse_date(date_to):
        conds.append(Voucher.voucher_date <= d)

    total = await db.scalar(select(func.count()).select_from(Voucher).where(*conds)) or 0
    rows = (
        await db.execute(
            select(Voucher).where(*conds).order_by(Voucher.id.desc()).offset((page - 1) * size).limit(size)
        )
    ).unique().scalars().all()
    return VoucherPage(total=int(total), items=[_out(v) for v in rows])


@router.get("/{voucher_id}", response_model=VoucherOut)
async def get_voucher(voucher_id: int, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    return _out(await _load_owned(db, voucher_id, user_id))


@router.post("", response_model=VoucherOut, status_code=status.HTTP_201_CREATED)
async def create_voucher_api(body: VoucherCreate, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    try:
        v = await create_voucher(
            db,
            user_id=user_id,
            voucher_date=_parse_date(body.voucher_date) or date.today(),
            summary=body.summary,
            raw_lines=[line.model_dump() for line in body.lines],
            source="manual",
            invoice_id=body.invoice_id,
            rule_codes=body.rule_codes,
            remark=body.remark,
        )
    except VoucherValidationError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, e.errors) from e
    return _out(v)


@router.put("/{voucher_id}", response_model=VoucherOut)
async def update_voucher_api(
    voucher_id: int, body: VoucherUpdate, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)
):
    v = await _load_owned(db, voucher_id, user_id)
    try:
        v = await update_voucher(
            db,
            v,
            summary=body.summary,
            raw_lines=[line.model_dump() for line in body.lines] if body.lines is not None else None,
            remark=body.remark,
        )
    except VoucherValidationError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, e.errors) from e
    if body.voucher_date is not None:
        v.voucher_date = _parse_date(body.voucher_date) or v.voucher_date
        await db.commit()
        await db.refresh(v)
    return _out(v)


@router.post("/{voucher_id}/void", response_model=VoucherOut)
async def void_voucher_api(
    voucher_id: int, body: VoucherVoid, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)
):
    v = await _load_owned(db, voucher_id, user_id)
    try:
        v = await void_voucher(db, v, body.reason)
    except VoucherValidationError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, e.errors) from e
    return _out(v)


@router.delete("/{voucher_id}", response_model=VoucherOut)
async def delete_voucher(voucher_id: int, user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    """删除 = 作废（软删除），保留审计痕迹。"""
    return await void_voucher_api(voucher_id, VoucherVoid(reason="用户删除"), user_id, db)


# ---------- 科目表 ----------
accounts_router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@accounts_router.get("", response_model=list[AccountOut])
async def list_accounts(user_id: CurrentUserId, db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Account).where(Account.is_active.is_(True)).order_by(Account.code))).scalars().all()
    return [
        AccountOut(
            code=a.code, name=a.name, category=a.category, direction=a.direction,
            parent_code=a.parent_code, is_leaf=bool(a.is_leaf),
        )
        for a in rows
    ]
