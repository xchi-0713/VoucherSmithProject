"""发票校验与凭证服务的单元测试。"""
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.models import Account, Rule, User
from app.services.invoice.validate import (
    InvoiceData,
    Issue,
    ValidationResult,
    parse_date,
    parse_tax_rate,
    to_decimal,
    validate_invoice,
)
from app.services.voucher.voucher_service import (
    LineIn,
    VoucherValidationError,
    normalize_lines,
    validate_lines,
)


def test_amount_arithmetic_ok():
    data = InvoiceData(
        invoice_type="增值税普通发票", invoice_number="12345678", invoice_date="2026-01-15",
        seller_name="某酒店", buyer_name="个人", buyer_type="个人",
        amount="300.00", tax_amount="18.00", total_amount="318.00", tax_rate="6%",
    )
    r = validate_invoice(data, today=__import__("datetime").date(2026, 12, 29))
    assert r.status == "warning"  # 个人抬头 → warning
    assert any(i.code == "PERSONAL_TITLE" for i in r.issues)


def test_amount_mismatch_invalid():
    data = InvoiceData(
        invoice_number="12345678", invoice_date="2026-01-15", seller_name="某酒店",
        amount="300.00", tax_amount="18.00", total_amount="319.00", tax_rate="6%",
    )
    r = validate_invoice(data, today=__import__("datetime").date(2026, 12, 29))
    assert r.status == "invalid"
    assert any(i.code == "AMOUNT_MISMATCH" for i in r.issues)


def test_future_date_invalid():
    data = InvoiceData(
        invoice_number="12345678", invoice_date="2030-01-01", seller_name="x",
        amount="100.00", tax_amount="6.00", total_amount="106.00", tax_rate="6%",
    )
    r = validate_invoice(data, today=__import__("datetime").date(2026, 12, 29))
    assert r.status == "invalid"
    assert any(i.code == "FUTURE_DATE" for i in r.issues)


def test_tax_rate_consistency():
    data = InvoiceData(
        invoice_number="12345678", invoice_date="2026-01-15", seller_name="x",
        buyer_name="公司A", buyer_tax_no="91110000XX", buyer_type="企业",
        amount="1000.00", tax_amount="60.00", total_amount="1060.00", tax_rate="6%",
    )
    r = validate_invoice(data, today=__import__("datetime").date(2026, 12, 29))
    assert r.status == "valid", [i.message for i in r.issues]


def test_voucher_lines_balance():
    accounts = {
        "660201": Account(code="660201", name="管理费用-差旅费", category="损益", direction="借", is_leaf=True, is_active=True),
        "224101": Account(code="224101", name="其他应付款-个人报销", category="负债", direction="贷", is_leaf=True, is_active=True),
        "6602": Account(code="6602", name="管理费用", category="损益", direction="借", is_leaf=False, is_active=True),
    }
    lines = normalize_lines([
        {"summary": "报销住宿", "account_code": "660201", "debit": "318.00"},
        {"summary": "报销住宿", "account_code": "224101", "credit": "318.00"},
    ])
    validate_lines(lines, accounts)  # 应通过

    # 借贷不平
    bad = normalize_lines([
        {"summary": "a", "account_code": "660201", "debit": "318.00"},
        {"summary": "b", "account_code": "224101", "credit": "300.00"},
    ])
    with pytest.raises(VoucherValidationError) as e:
        validate_lines(bad, accounts)
    assert any("借贷不平" in msg for msg in e.value.errors)

    # 非末级科目
    nonleaf = normalize_lines([
        {"summary": "a", "account_code": "6602", "debit": "318.00"},
        {"summary": "b", "account_code": "224101", "credit": "318.00"},
    ])
    with pytest.raises(VoucherValidationError) as e:
        validate_lines(nonleaf, accounts)
    assert any("末级科目" in msg for msg in e.value.errors)


async def test_voucher_numbering(db):
    from datetime import date

    from app.services.voucher.voucher_service import create_voucher, next_voucher_no

    no1 = await next_voucher_no(db, 2026)
    no2 = await next_voucher_no(db, 2026)
    await db.commit()
    assert no1 == "记-2026-0001"
    assert no2 == "记-2026-0002"


async def test_rule_match(db):
    from app.services.rules.rule_service import get_active_rules, match_rules_by_keywords

    rules = await get_active_rules(db)
    hits = match_rules_by_keywords(rules, "住宿服务 某某酒店")
    assert hits and hits[0][0].code == "R01"
    hits2 = match_rules_by_keywords(rules, "餐饮服务")
    assert hits2 and hits2[0][0].code == "R04"


async def test_seed_data(db):
    accounts = (await db.execute(select(Account))).scalars().all()
    assert len(accounts) >= 50
    users = (await db.execute(select(User))).scalars().all()
    assert {u.username for u in users} >= {"demo", "premium"}
    rules = (await db.execute(select(Rule))).scalars().all()
    assert len(rules) == 16
