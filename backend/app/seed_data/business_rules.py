"""内置业务规则（费用类发票 → 记账凭证）。

适用场景：员工上传费用发票申请报销 / 公司记录费用支出。
每条规则包含：
- keywords：发票货物或应税劳务名称、明细中的关键词，用于匹配
- conditions：适用条件的自然语言描述（给 Agent 看）
- entries：标准分录模板。amount 取值：total=价税合计，amount=不含税金额，tax=税额
- credit_note：贷方科目的选择说明（员工垫付报销 vs 公司直接支付）
- tax_note：增值税 / 企业所得税处理要点
- basis：政策依据
"""

CREDIT_NOTE_PERSONAL = "员工垫付后报销：贷 224101 其他应付款-个人报销；公司账户直接支付：贷 1002 银行存款"

BUSINESS_RULES: list[dict] = [
    {
        "code": "R01",
        "name": "差旅住宿费",
        "keywords": ["住宿服务", "住宿费", "酒店", "客房", "宾馆", "民宿", "房费"],
        "conditions": "员工因公出差期间发生的住宿费用，发票货物或应税劳务名称为'住宿服务'，或明细含酒店、客房、房费等。",
        "entries": [
            {"side": "debit", "account_code": "660201", "account_name": "管理费用-差旅费", "amount": "total",
             "note": "个人抬头或普通发票：按价税合计全额计入"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "alt_note": "公司抬头的增值税专用发票（含数电专票）可抵扣进项税：借 660201 按不含税金额，借 22210101 应交税费-进项税额 按税额。",
        "tax_note": "个人抬头住宿发票进项税不得抵扣，按价税合计计入费用。企业所得税税前扣除以公司差旅费标准为限，超标部分应纳税调增。",
        "basis": "《企业会计准则第9号——职工薪酬》；《中央和国家机关差旅费管理办法》（财行〔2013〕531号，各地参照执行）",
    },
    {
        "code": "R02",
        "name": "差旅交通费（城际）",
        "keywords": ["运输服务", "客运服务", "铁路", "高铁", "火车票", "航空运输", "机票", "电子客票", "城际", "轮船", "长途汽车"],
        "conditions": "员工因公出差乘坐飞机、火车、轮船、长途汽车等城际交通工具发生的支出。",
        "entries": [
            {"side": "debit", "account_code": "660201", "account_name": "管理费用-差旅费", "amount": "total",
             "note": "普通发票或不可抵扣时按价税合计"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "alt_note": "取得注明旅客身份信息的航空运输电子客票行程单（9%）或铁路车票（9%）可计算抵扣进项税：借 22210101 按税额，借 660201 按不含税金额。",
        "tax_note": "国内旅客运输服务允许计算抵扣进项税，但仅限与本单位签订劳动合同的员工及接受劳务派遣的员工，且与本单位生产经营相关。其他旅客运输凭证（如长途汽车票）按 3% 计算抵扣。",
        "basis": "财政部 税务总局 海关总署公告2019年第39号；《企业会计准则第9号——职工薪酬》",
    },
    {
        "code": "R03",
        "name": "市内交通费",
        "keywords": ["出租车", "网约车", "滴滴", "停车费", "过路费", "通行费", "加油费", "市内交通", "公共交通", "地铁", "公交", "客运服务"],
        "conditions": "员工在市内因公出行发生的出租车、网约车、公交地铁、停车、过路、加油等支出。",
        "entries": [
            {"side": "debit", "account_code": "660204", "account_name": "管理费用-交通费", "amount": "total",
             "note": "按价税合计计入"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "tax_note": "出租车、网约车通常取得普通发票，进项税不得抵扣；通行费电子发票可按 3%（高速公路）/ 5%（一、二级公路）计算抵扣。",
        "basis": "《财政部 国家税务总局关于租入固定资产进项税额抵扣等增值税政策的通知》（财税〔2017〕90号）；《企业所得税法》第八条",
    },
    {
        "code": "R04",
        "name": "业务招待费",
        "keywords": ["餐饮服务", "餐费", "宴请", "招待", "用餐", "酒水", "烟酒"],
        "conditions": "因经营管理需要招待客户、合作方发生的餐饮、烟酒、礼品等支出。",
        "entries": [
            {"side": "debit", "account_code": "660203", "account_name": "管理费用-业务招待费", "amount": "total",
             "note": "按价税合计全额计入，进项税不得抵扣"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "tax_note": "购进餐饮服务的进项税额不得从销项税额中抵扣。企业所得税按发生额的 60% 扣除，但最高不得超过当年销售（营业）收入的 5‰。",
        "basis": "《企业所得税法实施条例》第四十三条；《营业税改征增值税试点实施办法》（财税〔2016〕36号附件1）第二十七条",
    },
    {
        "code": "R05",
        "name": "办公用品",
        "keywords": ["办公用品", "文具", "纸张", "打印纸", "文件夹", "笔记本", "签字笔", "硒鼓", "墨盒", "耗材", "办公耗材"],
        "conditions": "日常办公使用的文具、纸张、打印耗材等低值消耗品，单价较低。",
        "entries": [
            {"side": "debit", "account_code": "660202", "account_name": "管理费用-办公费", "amount": "total",
             "note": "普通发票或个人抬头：按价税合计"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "alt_note": "公司抬头增值税专用发票可抵扣：借 660202 按不含税金额，借 22210101 按税额（13%）。",
        "tax_note": "办公用品取得专票可抵扣进项税（税率 13%）；企业所得税可据实扣除。",
        "basis": "财税〔2016〕36号；《企业所得税法》第八条",
    },
    {
        "code": "R06",
        "name": "办公设备（固定资产）",
        "keywords": ["计算机", "电脑", "笔记本", "打印机", "复印机", "投影仪", "服务器", "家具", "空调", "办公设备", "电子设备"],
        "conditions": "单价 5000 元以上、使用年限超过 1 年的办公设备、电子设备、家具等，应作为固定资产核算。",
        "entries": [
            {"side": "debit", "account_code": "1601", "account_name": "固定资产", "amount": "total",
             "note": "普通发票或不可抵扣时按价税合计入固定资产原值"},
            {"side": "credit", "account_code": "1002", "account_name": "银行存款", "amount": "total",
             "note": "通常由公司直接支付；员工垫付则贷 224101"},
        ],
        "alt_note": "取得专票可抵扣：借 1601 按不含税金额，借 22210101 按税额（13%）。",
        "tax_note": "单位价值不超过 500 万元的设备器具，允许一次性计入当期成本费用在税前扣除（政策延续至 2027 年 12 月 31 日），但会计上仍应作为固定资产分期计提折旧，形成税会差异需纳税调整。",
        "basis": "《企业会计准则第4号——固定资产》；财税〔2018〕54号；财政部 税务总局公告2023年第37号",
    },
    {
        "code": "R07",
        "name": "低值易耗品",
        "keywords": ["低值易耗品", "工具", "鼠标", "键盘", "插线板", "收纳", "小家具", "器皿", "劳保用品"],
        "conditions": "单价 5000 元以下、使用年限不足 1 年或价值较低的办公用具、工具、劳保用品等。",
        "entries": [
            {"side": "debit", "account_code": "141101", "account_name": "周转材料-低值易耗品", "amount": "total",
             "note": "入库时；领用时一次性摊销 借 660213 管理费用-低值易耗品摊销"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "alt_note": "金额较小的可直接计入 660202 管理费用-办公费，简化处理。",
        "tax_note": "取得专票可抵扣进项税；金额较小的可一次性税前扣除。",
        "basis": "《企业会计准则第1号——存货》；《企业所得税法》第八条",
    },
    {
        "code": "R08",
        "name": "通讯费",
        "keywords": ["电信服务", "通讯费", "电话费", "网络费", "宽带", "上网费", "移动通信", "数据流量", "基础电信", "增值电信"],
        "conditions": "办公电话费、网络宽带费、员工工作用通讯补贴等。",
        "entries": [
            {"side": "debit", "account_code": "660205", "account_name": "管理费用-通讯费", "amount": "total",
             "note": "普通发票或个人抬头：按价税合计"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "alt_note": "公司抬头专票可抵扣：基础电信服务 9%，增值电信服务 6%。",
        "tax_note": "个人抬头的通讯费发票原则上不得作为企业所得税税前扣除凭证，实务中可凭公司制度以补贴形式随工资薪金发放。",
        "basis": "财税〔2016〕36号；《企业所得税税前扣除凭证管理办法》（国家税务总局公告2018年第28号）",
    },
    {
        "code": "R09",
        "name": "水电费",
        "keywords": ["供电", "电费", "水费", "自来水", "燃气", "供电服务", "热力", "供暖"],
        "conditions": "办公场所发生的水费、电费、燃气费、供暖费等。",
        "entries": [
            {"side": "debit", "account_code": "660206", "account_name": "管理费用-水电费", "amount": "total",
             "note": "普通发票：按价税合计"},
            {"side": "credit", "account_code": "1002", "account_name": "银行存款", "amount": "total",
             "note": "通常由公司直接支付；员工垫付则贷 224101"},
        ],
        "alt_note": "公司抬头专票可抵扣：借 660206 按不含税金额，借 22210101 按税额（电 13%、水 9%、燃气 9%）。",
        "tax_note": "水电燃气取得专票可抵扣进项税；租用办公场所若以房东名义开具，需凭分割单等凭证扣除。",
        "basis": "财税〔2016〕36号；国家税务总局公告2018年第28号第十九条",
    },
    {
        "code": "R10",
        "name": "房屋租赁费",
        "keywords": ["不动产经营租赁", "租赁费", "房租", "租金", "物业费", "物业管理", "场地租赁", "办公室租金"],
        "conditions": "租用办公场所、仓库等支付的租金、物业费。",
        "entries": [
            {"side": "debit", "account_code": "660207", "account_name": "管理费用-租赁费", "amount": "total",
             "note": "短期租赁（≤12个月）或低价值资产租赁简化处理时直接计入费用"},
            {"side": "credit", "account_code": "1002", "account_name": "银行存款", "amount": "total",
             "note": "通常由公司直接支付"},
        ],
        "alt_note": "新租赁准则下，非短期租赁应确认使用权资产和租赁负债：借 使用权资产，贷 租赁负债；再按期计提折旧和利息。",
        "tax_note": "不动产租赁进项税税率 9%（出租方 2016 年 4 月 30 日前取得的不动产可选 5% 简易计税），公司抬头专票可抵扣。",
        "basis": "《企业会计准则第21号——租赁》（财会〔2018〕35号）；财税〔2016〕36号",
    },
    {
        "code": "R11",
        "name": "培训费与会议费",
        "keywords": ["培训费", "教育服务", "会议费", "会务费", "场地费", "研讨会", "讲座", "培训服务"],
        "conditions": "员工培训、参加外部课程，或召开会议支付的场地、会务费用。",
        "entries": [
            {"side": "debit", "account_code": "660209", "account_name": "管理费用-职工教育经费", "amount": "total",
             "note": "培训费计入职工教育经费；会议费计入 660210 管理费用-会议费"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "tax_note": "职工教育经费不超过工资薪金总额 8% 的部分准予税前扣除，超过部分准予结转以后纳税年度扣除。会议费需保留会议通知、议程、签到表等证明资料；餐饮部分进项税不得抵扣。",
        "basis": "财税〔2018〕51号；《企业所得税法实施条例》第四十二条",
    },
    {
        "code": "R12",
        "name": "咨询服务费",
        "keywords": ["咨询服务", "技术服务", "专业服务", "顾问费", "审计费", "法律服务", "代理服务", "信息服务", "软件服务", "设计服务", "鉴证服务"],
        "conditions": "支付给外部机构或个人的咨询、技术、法律、审计、设计等专业服务费用。",
        "entries": [
            {"side": "debit", "account_code": "660208", "account_name": "管理费用-咨询费", "amount": "total",
             "note": "普通发票：按价税合计"},
            {"side": "credit", "account_code": "1002", "account_name": "银行存款", "amount": "total",
             "note": "通常由公司直接支付；员工垫付则贷 224101"},
        ],
        "alt_note": "取得专票可抵扣：借 660208 按不含税金额，借 22210101 按税额（现代服务 6%）。",
        "tax_note": "现代服务业专票税率 6% 可抵扣进项税；企业所得税据实扣除。",
        "basis": "财税〔2016〕36号；《企业所得税法》第八条",
    },
    {
        "code": "R13",
        "name": "广告宣传费",
        "keywords": ["广告服务", "广告费", "宣传费", "推广费", "媒体投放", "广告制作", "宣传品", "宣传材料"],
        "conditions": "为推广产品或品牌发生的广告制作、媒体投放、宣传品等费用。",
        "entries": [
            {"side": "debit", "account_code": "660101", "account_name": "销售费用-广告费", "amount": "total",
             "note": "广告费计入 660101；业务宣传费计入 660102"},
            {"side": "credit", "account_code": "1002", "account_name": "银行存款", "amount": "total",
             "note": "通常由公司直接支付；员工垫付则贷 224101"},
        ],
        "alt_note": "取得专票可抵扣：借 660101 按不含税金额，借 22210101 按税额（6%）。",
        "tax_note": "广告费和业务宣传费不超过当年销售（营业）收入 15% 的部分准予扣除，超过部分准予结转以后年度扣除；化妆品制造或销售、医药制造和饮料制造企业扣除比例为 30%。",
        "basis": "《企业所得税法实施条例》第四十四条；财政部 税务总局公告2020年第43号",
    },
    {
        "code": "R14",
        "name": "员工福利费",
        "keywords": ["食品", "饮料", "节日礼品", "慰问品", "福利", "职工食堂", "工作餐", "团建", "生日", "福利品", "水果"],
        "conditions": "用于员工集体福利的食品、礼品、慰问品、团建活动等支出。",
        "entries": [
            {"side": "debit", "account_code": "221102", "account_name": "应付职工薪酬-职工福利费", "amount": "total",
             "note": "先通过应付职工薪酬核算，期末结转 借 6602 管理费用 贷 221102"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "tax_note": "用于集体福利的购进货物进项税额不得抵扣。职工福利费不超过工资薪金总额 14% 的部分准予税前扣除。",
        "basis": "《企业所得税法实施条例》第四十条；财税〔2016〕36号附件1第二十七条",
    },
    {
        "code": "R15",
        "name": "快递物流费",
        "keywords": ["物流辅助服务", "快递费", "收派服务", "仓储服务", "邮寄", "运输服务", "货运", "装卸搬运"],
        "conditions": "寄送文件、物品发生的快递、邮寄、货运、仓储、装卸费用。",
        "entries": [
            {"side": "debit", "account_code": "660211", "account_name": "管理费用-快递费", "amount": "total",
             "note": "管理部门寄递计入管理费用；销售环节运输计入 660103 销售费用-运输费"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "alt_note": "取得专票可抵扣：收派服务 6%、交通运输服务 9%。",
        "tax_note": "快递物流取得专票可抵扣进项税；企业所得税据实扣除。",
        "basis": "财税〔2016〕36号；《企业所得税法》第八条",
    },
    {
        "code": "R16",
        "name": "其他费用（需人工复核）",
        "keywords": [],
        "conditions": "以上规则均不匹配时使用，必须提示用户人工复核费用性质与科目归属。",
        "entries": [
            {"side": "debit", "account_code": "660299", "account_name": "管理费用-其他", "amount": "total",
             "note": "暂计入其他，待复核后调整"},
            {"side": "credit", "account_code": "224101", "account_name": "其他应付款-个人报销", "amount": "total",
             "note": CREDIT_NOTE_PERSONAL},
        ],
        "tax_note": "无明确税务处理口径，需结合业务实质判断可否税前扣除、进项税可否抵扣。",
        "basis": "《企业会计准则——基本准则》可靠性要求",
    },
]


def rule_map() -> dict[str, dict]:
    return {r["code"]: r for r in BUSINESS_RULES}


def match_rules(keywords_text: str) -> list[str]:
    """根据发票明细文本做关键词匹配，返回命中的规则编码（按命中关键词数量降序）。"""
    if not keywords_text:
        return []
    scores: dict[str, int] = {}
    for rule in BUSINESS_RULES:
        hits = sum(1 for kw in rule["keywords"] if kw and kw in keywords_text)
        if hits:
            scores[rule["code"]] = hits
    return [code for code, _ in sorted(scores.items(), key=lambda x: -x[1])]
