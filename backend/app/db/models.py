"""数据库模型（SQLAlchemy 2.0，async）。

业务库为 MySQL 8.0；单元测试用内存 SQLite 跑同一套模型。
"""
from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.mysql import LONGTEXT, MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _long_text() -> Text:
    return Text().with_variant(LONGTEXT(), "mysql")


def _medium_text() -> Text:
    return Text().with_variant(MEDIUMTEXT(), "mysql")


class UserRole(StrEnum):
    user = "user"
    premium = "premium"


class InvoiceStatus(StrEnum):
    valid = "valid"
    warning = "warning"
    invalid = "invalid"
    duplicate = "duplicate"


class VoucherStatus(StrEnum):
    active = "active"
    void = "void"


class FileKind(StrEnum):
    unknown = "unknown"
    invoice = "invoice"
    rule = "rule"
    other = "other"


# ---------------------------------------------------------------------------
# 用户 / 会话 / 消息
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    full_name: Mapped[str] = mapped_column(String(64), default="")
    role: Mapped[str] = mapped_column(String(16), default=UserRole.user.value)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    sessions: Mapped[list[ChatSession]] = relationship(back_populates="user")


class ChatSession(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(128), default="新对话")
    # AgentScope AgentState 序列化结果，用于跨请求恢复对话上下文
    state_json: Mapped[str | None] = mapped_column(_long_text(), nullable=True)
    # 当前是否在等待用户确认工具调用
    pending_confirm: Mapped[bool] = mapped_column(Boolean, default=False)
    # 等待确认时保存 RequireUserConfirmEvent 的 JSON，用于恢复时构造确认结果
    pending_event_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="sessions")
    messages: Mapped[list[Message]] = relationship(
        back_populates="session", order_by="Message.id", cascade="all, delete-orphan"
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    msg_id: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(16))
    # AgentScope Msg 的 JSON
    content_json: Mapped[str] = mapped_column(_long_text())
    # 该消息关联的上传文件 id 列表（仅用户消息）
    file_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    session: Mapped[ChatSession] = relationship(back_populates="messages")


# ---------------------------------------------------------------------------
# 文件 / 发票
# ---------------------------------------------------------------------------
class FileRecord(Base):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.id"), nullable=True)
    original_name: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(512))
    file_hash: Mapped[str] = mapped_column(String(64), index=True)
    content_type: Mapped[str] = mapped_column(String(128), default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    kind: Mapped[str] = mapped_column(String(16), default=FileKind.unknown.value)
    extracted_text: Mapped[str | None] = mapped_column(_medium_text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (UniqueConstraint("user_id", "invoice_number", name="uq_user_invoice_no"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id"))
    invoice_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    invoice_type: Mapped[str] = mapped_column(String(16), default="")  # 专票/普票/数电票
    invoice_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    seller_name: Mapped[str] = mapped_column(String(128), default="")
    seller_tax_no: Mapped[str | None] = mapped_column(String(32), nullable=True)
    buyer_name: Mapped[str] = mapped_column(String(128), default="")
    buyer_tax_no: Mapped[str | None] = mapped_column(String(32), nullable=True)
    buyer_type: Mapped[str] = mapped_column(String(8), default="")  # 个人/企业
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2), default=0)  # 不含税金额
    tax_amount: Mapped[float] = mapped_column(Numeric(18, 2), default=0)  # 税额
    total_amount: Mapped[float] = mapped_column(Numeric(18, 2), default=0)  # 价税合计
    tax_rate: Mapped[float | None] = mapped_column(Numeric(9, 4), nullable=True)
    items: Mapped[list] = mapped_column(JSON, default=list)  # 明细行
    status: Mapped[str] = mapped_column(String(16), default=InvoiceStatus.valid.value)
    issues: Mapped[list] = mapped_column(JSON, default=list)  # [{"level","code","message"}]
    raw_text: Mapped[str | None] = mapped_column(_medium_text(), nullable=True)
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    voucher_id: Mapped[int | None] = mapped_column(ForeignKey("vouchers.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    voucher: Mapped[Voucher | None] = relationship(back_populates="invoice")


# ---------------------------------------------------------------------------
# 凭证
# ---------------------------------------------------------------------------
class Voucher(Base):
    __tablename__ = "vouchers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    voucher_no: Mapped[str] = mapped_column(String(32), unique=True)
    voucher_date: Mapped[date] = mapped_column(Date)
    summary: Mapped[str] = mapped_column(String(255), default="")
    source: Mapped[str] = mapped_column(String(16), default="agent")  # agent / manual
    status: Mapped[str] = mapped_column(String(16), default=VoucherStatus.active.value)
    void_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_codes: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    lines: Mapped[list[VoucherLine]] = relationship(
        back_populates="voucher", order_by="VoucherLine.line_no", cascade="all, delete-orphan",
        lazy="joined",
    )
    invoice: Mapped[Invoice | None] = relationship(back_populates="voucher", lazy="joined")


class VoucherLine(Base):
    __tablename__ = "voucher_lines"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(ForeignKey("vouchers.id"), index=True)
    line_no: Mapped[int] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(String(255), default="")
    account_code: Mapped[str] = mapped_column(String(32))
    account_name: Mapped[str] = mapped_column(String(128))
    debit: Mapped[float] = mapped_column(Numeric(18, 2), default=0)
    credit: Mapped[float] = mapped_column(Numeric(18, 2), default=0)

    voucher: Mapped[Voucher] = relationship(back_populates="lines")


# ---------------------------------------------------------------------------
# 科目表 / 业务规则 / 知识文档 / 计数器
# ---------------------------------------------------------------------------
class Account(Base):
    __tablename__ = "account_chart"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(16))  # 资产/负债/共同/权益/成本/损益
    direction: Mapped[str] = mapped_column(String(4))  # 借/贷
    parent_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_leaf: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Rule(Base):
    __tablename__ = "rules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    conditions: Mapped[str] = mapped_column(Text, default="")
    # [{"side": "debit"|"credit", "account_code", "account_name", "amount": "total"|"amount"|"tax", "note"}]
    entries: Mapped[list] = mapped_column(JSON, default=list)
    tax_note: Mapped[str] = mapped_column(Text, default="")
    basis: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    source: Mapped[str] = mapped_column(String(16), default="builtin")  # builtin / uploaded
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class KnowledgeDoc(Base):
    __tablename__ = "knowledge_docs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(128))
    doc_type: Mapped[str] = mapped_column(String(16), default="knowledge")  # rule / knowledge
    content: Mapped[str] = mapped_column(_medium_text())
    source: Mapped[str] = mapped_column(String(16), default="builtin")  # builtin / uploaded
    document_id: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 向量库中的 id
    file_id: Mapped[int | None] = mapped_column(ForeignKey("files.id"), nullable=True)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class Counter(Base):
    """按 (凭证字, 年度) 取号的计数器。"""

    __tablename__ = "counters"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, default=0)
