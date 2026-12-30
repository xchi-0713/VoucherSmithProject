"""内置会计科目表（《企业会计准则》常用科目，含二级明细）。

code 为 4 位的是一级科目，6 位的是二级明细；只有 is_leaf=True 的科目可以直接记账。
direction 表示该科目的余额方向（借 / 贷）。
"""

ACCOUNTS: list[dict] = [
    # ---------- 资产 ----------
    {"code": "1001", "name": "库存现金", "category": "资产", "direction": "借", "parent": None},
    {"code": "1002", "name": "银行存款", "category": "资产", "direction": "借", "parent": None},
    {"code": "1012", "name": "其他货币资金", "category": "资产", "direction": "借", "parent": None},
    {"code": "1122", "name": "应收账款", "category": "资产", "direction": "借", "parent": None},
    {"code": "1123", "name": "预付账款", "category": "资产", "direction": "借", "parent": None},
    {"code": "1221", "name": "其他应收款", "category": "资产", "direction": "借", "parent": None},
    {"code": "1403", "name": "原材料", "category": "资产", "direction": "借", "parent": None},
    {"code": "1405", "name": "库存商品", "category": "资产", "direction": "借", "parent": None},
    {"code": "1411", "name": "周转材料", "category": "资产", "direction": "借", "parent": None, "leaf": False},
    {"code": "141101", "name": "周转材料-低值易耗品", "category": "资产", "direction": "借", "parent": "1411"},
    {"code": "1601", "name": "固定资产", "category": "资产", "direction": "借", "parent": None},
    {"code": "1602", "name": "累计折旧", "category": "资产", "direction": "贷", "parent": None},
    {"code": "1801", "name": "长期待摊费用", "category": "资产", "direction": "借", "parent": None},
    # ---------- 负债 ----------
    {"code": "2001", "name": "短期借款", "category": "负债", "direction": "贷", "parent": None},
    {"code": "2202", "name": "应付账款", "category": "负债", "direction": "贷", "parent": None},
    {"code": "2203", "name": "预收账款", "category": "负债", "direction": "贷", "parent": None},
    {"code": "2211", "name": "应付职工薪酬", "category": "负债", "direction": "贷", "parent": None, "leaf": False},
    {"code": "221101", "name": "应付职工薪酬-工资", "category": "负债", "direction": "贷", "parent": "2211"},
    {"code": "221102", "name": "应付职工薪酬-职工福利费", "category": "负债", "direction": "贷", "parent": "2211"},
    {"code": "221103", "name": "应付职工薪酬-职工教育经费", "category": "负债", "direction": "贷", "parent": "2211"},
    {"code": "2221", "name": "应交税费", "category": "负债", "direction": "贷", "parent": None, "leaf": False},
    {"code": "22210101", "name": "应交税费-应交增值税-进项税额", "category": "负债", "direction": "借", "parent": "2221"},
    {"code": "22210105", "name": "应交税费-应交增值税-销项税额", "category": "负债", "direction": "贷", "parent": "2221"},
    {"code": "2241", "name": "其他应付款", "category": "负债", "direction": "贷", "parent": None, "leaf": False},
    {"code": "224101", "name": "其他应付款-个人报销", "category": "负债", "direction": "贷", "parent": "2241"},
    {"code": "224102", "name": "其他应付款-押金保证金", "category": "负债", "direction": "贷", "parent": "2241"},
    # ---------- 权益 ----------
    {"code": "4001", "name": "实收资本", "category": "权益", "direction": "贷", "parent": None},
    {"code": "4103", "name": "本年利润", "category": "权益", "direction": "贷", "parent": None},
    # ---------- 成本 ----------
    {"code": "5001", "name": "生产成本", "category": "成本", "direction": "借", "parent": None},
    {"code": "5101", "name": "制造费用", "category": "成本", "direction": "借", "parent": None},
    # ---------- 损益 ----------
    {"code": "6001", "name": "主营业务收入", "category": "损益", "direction": "贷", "parent": None},
    {"code": "6051", "name": "其他业务收入", "category": "损益", "direction": "贷", "parent": None},
    {"code": "6401", "name": "主营业务成本", "category": "损益", "direction": "借", "parent": None},
    {"code": "6402", "name": "其他业务成本", "category": "损益", "direction": "借", "parent": None},
    {"code": "6601", "name": "销售费用", "category": "损益", "direction": "借", "parent": None, "leaf": False},
    {"code": "660101", "name": "销售费用-广告费", "category": "损益", "direction": "借", "parent": "6601"},
    {"code": "660102", "name": "销售费用-业务宣传费", "category": "损益", "direction": "借", "parent": "6601"},
    {"code": "660103", "name": "销售费用-运输费", "category": "损益", "direction": "借", "parent": "6601"},
    {"code": "6602", "name": "管理费用", "category": "损益", "direction": "借", "parent": None, "leaf": False},
    {"code": "660201", "name": "管理费用-差旅费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660202", "name": "管理费用-办公费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660203", "name": "管理费用-业务招待费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660204", "name": "管理费用-交通费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660205", "name": "管理费用-通讯费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660206", "name": "管理费用-水电费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660207", "name": "管理费用-租赁费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660208", "name": "管理费用-咨询费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660209", "name": "管理费用-职工教育经费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660210", "name": "管理费用-会议费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660211", "name": "管理费用-快递费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660212", "name": "管理费用-折旧费", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660213", "name": "管理费用-低值易耗品摊销", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "660299", "name": "管理费用-其他", "category": "损益", "direction": "借", "parent": "6602"},
    {"code": "6603", "name": "财务费用", "category": "损益", "direction": "借", "parent": None},
    {"code": "6711", "name": "营业外支出", "category": "损益", "direction": "借", "parent": None},
]


def account_map() -> dict[str, dict]:
    return {a["code"]: a for a in ACCOUNTS}
