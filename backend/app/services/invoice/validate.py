"""发票字段模型与程序化校验。

校验只做确定性判断（算术、必填、日期、抬头），不依赖大模型。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from pydantic import BaseModel, Field

AMOUNT_TOLERANCE = Decimal("0.01")
VALID_TAX_RATES = {Decimal("0"), Decimal("0.01"), Decimal("0.03"), Decimal("0.04"), Decimal("0.05"),
                   Decimal("0.06"), Decimal("0.09"), Decimal("0.10"), Decimal("0.11"), Decimal("0.13")}
KNOWN_INVOICE_TYPES = {"增值税专用发票", "增值税普通发票", "增值税电子普通发票", "增值税电子专用发票",
                       "电子发票（增值税专用发票）", "电子发票（普通发票）", "数电票", "专用发票", "普通发票",
                       "机动车销售统一发票", "定额发票", "通行费发票", "其他"}


class InvoiceItem(BaseModel):
    """发票明细行。"""
    name: str = Field(default="", description="货物或应税劳务名称")
    spec: str = Field(default="", description="规格型号")
    unit: str = Field(default="", description="单位")
    quantity: str | None = None
    unit_price: str | None = None
    amount: str | None = Field(default=None, description="不含税金额")
    tax_rate: str | None = Field(default=None, description="税率，如 6%")
    tax_amount: str | None = Field(default=None, description="税额")


class InvoiceData(BaseModel):
    """从发票 PDF 中抽取的结构化字段。金额全部为字符串，保留两位小数。"""
    invoice_type: str = Field(default="", description="发票类型：专票/普票/数电票等")
    invoice_code: str | None = Field(default=None, description="发票代码（数电票无）")
    invoice_number: str | None = Field(default=None, description="发票号码")
    invoice_date: str | None = Field(default=None, description="开票日期 YYYY-MM-DD")
    seller_name: str = Field(default="", description="销售方名称")
    seller_tax_no: str | None = Field(default=None, description="销售方纳税人识别号")
    buyer_name: str = Field(default="", description="购买方名称")
    buyer_tax_no: str | None = Field(default=None, description="购买方纳税人识别号（个人为空）")
    buyer_type: str = Field(default="", description="购买方类型：个人 / 企业")
    amount: str | None = Field(default=None, description="合计金额（不含税）")
    tax_amount: str | None = Field(default=None, description="合计税额")
    total_amount: str | None = Field(default=None, description="价税合计")
    tax_rate: str | None = Field(default=None, description="主要税率，多税率时填主要的或留空")
    items: list[InvoiceItem] = Field(default_factory=list, description="明细行")
    remark: str = Field(default="", description="备注")


@dataclass
class Issue:
    level: str  # error / warning / info
    code: str
    message: str


@dataclass
class ValidationResult:
    status: str  # valid / warning / invalid
    issues: list[Issue] = field(default_factory=list)

    def issues_as_dicts(self) -> list[dict]:
        return [asdict(i) for i in self.issues]


def to_decimal(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        d = Decimal(str(value).replace(",", "").replace("¥", "").replace("￥", "").strip())
    except (InvalidOperation, ValueError):
        return None
    return d.quantize(AMOUNT_TOLERANCE, rounding=ROUND_HALF_UP)


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    s = value.strip().replace("年", "-").replace("月", "-").replace("日", "")
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            from datetime import datetime

            return datetime.strptime(s[: len(fmt) + 2] if "%H" in fmt else s, fmt).date()
        except ValueError:
            continue
    return None


def parse_tax_rate(value: str | None) -> Decimal | None:
    if value is None or value == "":
        return None
    s = str(value).strip().replace("%", "")
    try:
        d = Decimal(s)
    except InvalidOperation:
        return None
    return d / 100 if d > 1 else d


def validate_invoice(data: InvoiceData, today: date | None = None) -> ValidationResult:
    """执行确定性校验，返回状态与问题列表。"""
    today = today or date.today()
    issues: list[Issue] = []

    # 1. 必填字段
    if not data.invoice_number:
        issues.append(Issue("error", "MISSING_NUMBER", "缺少发票号码，无法查重与入账"))
    if not data.invoice_date:
        issues.append(Issue("error", "MISSING_DATE", "缺少开票日期"))
    if not data.seller_name:
        issues.append(Issue("error", "MISSING_SELLER", "缺少销售方名称"))

    amount = to_decimal(data.amount)
    tax = to_decimal(data.tax_amount)
    total = to_decimal(data.total_amount)

    if total is None:
        issues.append(Issue("error", "MISSING_TOTAL", "缺少价税合计金额"))
    elif total <= 0:
        issues.append(Issue("error", "NON_POSITIVE", "价税合计必须大于 0"))

    # 2. 金额勾稽：金额 + 税额 = 价税合计
    if amount is not None and tax is not None and total is not None:
        if amount + tax != total:
            issues.append(Issue(
                "error", "AMOUNT_MISMATCH",
                f"金额 {amount} + 税额 {tax} = {amount + tax}，与价税合计 {total} 不一致",
            ))
    elif amount is None and tax is None and total is not None:
        issues.append(Issue("warning", "MISSING_BREAKDOWN", "缺少不含税金额与税额明细，无法核对勾稽关系"))

    # 3. 税率与税额
    rate = parse_tax_rate(data.tax_rate)
    if rate is not None and amount is not None and tax is not None:
        expected = (amount * rate).quantize(AMOUNT_TOLERANCE, rounding=ROUND_HALF_UP)
        if abs(expected - tax) > AMOUNT_TOLERANCE:
            issues.append(Issue(
                "warning", "TAX_RATE_MISMATCH",
                f"税额 {tax} 与 金额 {amount} × 税率 {rate:.0%} = {expected} 不一致（可能是多税率发票）",
            ))
    if rate is not None and rate not in VALID_TAX_RATES:
        issues.append(Issue("warning", "UNUSUAL_TAX_RATE", f"税率 {rate:.0%} 不是常见增值税税率"))

    # 4. 明细行合计
    if data.items:
        item_amount = sum((to_decimal(i.amount) or Decimal("0") for i in data.items), Decimal("0"))
        item_tax = sum((to_decimal(i.tax_amount) or Decimal("0") for i in data.items), Decimal("0"))
        if total is not None and item_amount + item_tax > 0 and abs(item_amount + item_tax - total) > AMOUNT_TOLERANCE:
            issues.append(Issue(
                "warning", "ITEMS_SUM_MISMATCH",
                f"明细行合计 {item_amount + item_tax} 与价税合计 {total} 不一致",
            ))

    # 5. 日期
    inv_date = parse_date(data.invoice_date)
    if data.invoice_date and inv_date is None:
        issues.append(Issue("error", "BAD_DATE", f"开票日期格式无法识别：{data.invoice_date}"))
    elif inv_date is not None:
        if inv_date > today:
            issues.append(Issue("error", "FUTURE_DATE", f"开票日期 {inv_date} 晚于今天 {today}"))
        elif inv_date < date(2000, 1, 1):
            issues.append(Issue("warning", "OLD_DATE", f"开票日期 {inv_date} 过早，请确认是否正确"))

    # 6. 抬头
    if data.buyer_type == "个人" or (data.buyer_name and not data.buyer_tax_no):
        issues.append(Issue(
            "warning", "PERSONAL_TITLE",
            "购买方为个人抬头：进项税不得抵扣，一般不得作为企业所得税税前扣除凭证（员工差旅客运、小额零星等除外）",
        ))
    if data.buyer_type == "企业" and not data.buyer_tax_no:
        issues.append(Issue("warning", "MISSING_BUYER_TAX_NO", "购买方为企业但缺少纳税人识别号"))

    # 7. 发票类型
    if data.invoice_type and data.invoice_type not in KNOWN_INVOICE_TYPES:
        issues.append(Issue("info", "UNKNOWN_TYPE", f"发票类型「{data.invoice_type}」不在常见类型中"))

    levels = {i.level for i in issues}
    status = "invalid" if "error" in levels else ("warning" if "warning" in levels else "valid")
    return ValidationResult(status=status, issues=issues)


def items_text(data: InvoiceData) -> str:
    """把明细名称拼成一段文本，供规则匹配。"""
    return " ".join(filter(None, [i.name for i in data.items]))
