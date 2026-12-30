"""Pydantic 请求 / 响应模型。"""
from __future__ import annotations

from pydantic import BaseModel, Field


# ---------- 认证 ----------
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    id: int
    username: str
    full_name: str
    role: str


# ---------- 会话 ----------
class SessionCreate(BaseModel):
    title: str | None = None


class SessionInfo(BaseModel):
    id: int
    title: str
    pending_confirm: bool
    created_at: str | None = None
    updated_at: str | None = None


class MessageInfo(BaseModel):
    id: int
    msg_id: str
    role: str
    content: list[dict]  # AgentScope content blocks
    file_ids: list[int] = []
    created_at: str | None = None


# ---------- 对话 ----------
class ChatRequest(BaseModel):
    content: str = ""
    file_ids: list[int] = Field(default_factory=list)


class ConfirmRequest(BaseModel):
    reply_id: str
    confirmed: bool
    tool_call_ids: list[str] = Field(default_factory=list)  # 为空表示全部
    reason: str | None = None


# ---------- 文件 ----------
class FileInfo(BaseModel):
    id: int
    original_name: str
    size_bytes: int
    kind: str
    content_type: str


# ---------- 发票 ----------
class InvoiceInfo(BaseModel):
    id: int
    invoice_number: str | None
    invoice_type: str
    invoice_date: str | None
    seller_name: str
    buyer_name: str
    buyer_type: str
    amount: str
    tax_amount: str
    total_amount: str
    tax_rate: str | None
    status: str
    issues: list[dict]
    voucher_id: int | None
    file_id: int


# ---------- 凭证 ----------
class VoucherLineIn(BaseModel):
    summary: str = ""
    account_code: str = Field(min_length=1)
    debit: str | float = "0"
    credit: str | float = "0"


class VoucherCreate(BaseModel):
    voucher_date: str
    summary: str = Field(min_length=1, max_length=255)
    lines: list[VoucherLineIn] = Field(min_length=2)
    remark: str | None = None
    invoice_id: int | None = None
    rule_codes: list[str] = Field(default_factory=list)


class VoucherUpdate(BaseModel):
    voucher_date: str | None = None
    summary: str | None = None
    lines: list[VoucherLineIn] | None = None
    remark: str | None = None


class VoucherVoid(BaseModel):
    reason: str = Field(min_length=1, max_length=255)


class VoucherLineOut(BaseModel):
    line_no: int
    summary: str
    account_code: str
    account_name: str
    debit: str
    credit: str


class VoucherOut(BaseModel):
    id: int
    voucher_no: str
    voucher_date: str | None
    summary: str
    status: str
    source: str
    rule_codes: list[str]
    remark: str | None
    void_reason: str | None
    invoice_id: int | None
    total: str
    lines: list[VoucherLineOut]
    created_at: str | None = None
    updated_at: str | None = None


class VoucherPage(BaseModel):
    total: int
    items: list[VoucherOut]


# ---------- 科目 ----------
class AccountOut(BaseModel):
    code: str
    name: str
    category: str
    direction: str
    parent_code: str | None
    is_leaf: bool
