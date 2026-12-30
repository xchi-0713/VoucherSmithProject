# VoucherSmith 实施计划（Agent 智能体版）

## Context
构建一个基于 **AgentScope 2.0** 的对话式凭证智能体：用户登录后进入对话页，上传发票 PDF，智能体解析、校验、依据业务规则生成凭证并说明依据，返回凭证内容与跳转链接；凭证列表页支持增删改查；可通过 RAG 回答凭证业务知识；高级用户可上传业务规则文件，经确认后替换。项目目录目前为空（仅 `.idea/` 和 Python 3.13 的 `.venv/`）。

## 已确认的决策
| 项 | 决定 |
|---|---|
| 后端 | FastAPI + AgentScope 2.0.13（Python 3.13） |
| 前端 | React + TypeScript + Vite + Ant Design |
| 对话模型 | DeepSeek（`DeepSeekChatModel`），不支持图片输入 |
| 数据库 | MySQL 8.0，utf8mb4；地址账号由你在 settings 填写 |
| 配置 | `backend/app/settings.py`（pydantic-settings 读 `.env`）+ `.env.example` 占位 |
| Embedding | `services/rag/embedding.py` 留空方法 `embed(texts)`，由你填入现成代码 |
| 向量库 | 本地文件（MilvusLite `.db`，装不上则 Qdrant 本地路径），不入 git |
| 发票解析 | 先读 PDF 文本层（PyMuPDF），文本不足再 RapidOCR（开源、CPU、支持 Intel Mac） |
| 登录 | **不做 token**：校验账号密码后返回用户信息，前端保存 `userId` |
| 权限 | **所有业务接口按 userId 做归属校验**：请求头带 `X-User-Id`，后端校验会话/凭证/发票归属，越权返回 403 |
| 工具 | **统一定义一次，注册进 `Toolkit`**；通过 `is_state_injected` 获取会话上下文；高级功能用 `ToolGroup` 隔离 |
| 规则替换 | 解析上传文件，若为规则内容 → 弹确认（HITL）→ 用户确认后替换并更新向量库；仅高级用户 |

## 架构
```
前端 React(Vite)  ──HTTP + SSE──▶  FastAPI
                                   ├─ api/        auth · sessions · chat(SSE) · vouchers · files
                                   ├─ agent/      factory(按请求构建 Agent) · system_prompt · toolkit(工具注册)
                                   ├─ services/   invoice(解析/校验/查重) · voucher(校验/编号) · rules · rag
                                   ├─ db/         SQLAlchemy 2.0 async 模型
                                   └─ settings.py
MySQL 8.0：users · sessions · messages · files · invoices · vouchers · voucher_lines · rules · counters
本地：uploads/(发票与规则原件) · data/vectors.db(向量库)
```

## AgentScope 用法（已对照 2.0.13 文档与源码核实）
- `Agent(name, system_prompt, model, toolkit, middlewares, state)`；`reply_stream()` 产出 `AgentEvent`，文本用 `event.delta`
- **工具注册**：工具用 `FunctionTool(func)` 定义（docstring + 类型注解自动生成 schema），模块级只定义一次；`Toolkit(tools=[...], tool_groups=[...])` 注册后传给 `Agent(toolkit=...)`
- **会话上下文注入**：`FunctionTool(func, is_state_injected=True)`，Toolkit 调用时自动传入 `_agent_state: AgentState`，工具从 `_agent_state.session_id` 查出 user_id 做归属校验，无需按请求重建工具
- **工具分组**：`ToolGroup(name="rule_admin", description=..., tools=[...])`，`basic` 组始终激活；`rule_admin` 组只给高级用户注册
- **需确认的工具**：继承 `ToolBase`，`check_permissions` 返回 `PermissionBehavior.ASK` → 发 `RequireUserConfirmEvent(tool_calls)`，回复 `finished_reason=None` 暂停；恢复时传 `UserConfirmResultEvent(reply_id, confirm_results=[ConfirmResult(confirmed, tool_call)])`
- **状态**：`AgentState` 为 Pydantic 模型（含 `session_id`、`context: list[Msg]`、`reply_id`），`model_dump_json()` 存 `sessions.state_json`，`Agent(state=AgentState.model_validate_json(...))` 重建
- **消息**：`Msg` 为 Pydantic 模型，`model_dump_json()` 存 `messages`；前端按事件流增量渲染
- **RAG**：`KnowledgeBase(name, description, embedding_model, vector_store, collection)` + `RAGMiddleware(knowledge_bases=[kb], parameters=Parameters(mode="agentic"))`，自动提供 `search_knowledge` 工具；工具列表通过 `await mw.list_tools()` 加入 Toolkit
- 工具函数支持 async，返回值会被 Toolkit 包装成 `ToolChunk`；异常被捕获为 ERROR 结果回传给模型，模型可据此重试

## 数据模型
- `users`：username(唯一)、password_hash、full_name、role（`user` / `premium`）、is_active
- `sessions`：user_id、title、state_json(LONGTEXT)、created_at、updated_at
- `messages`：session_id、msg_id、role、content_json、file_ids(JSON)、created_at
- `files`：user_id、session_id、original_name、stored_path、file_hash、content_type、extracted_text(MEDIUMTEXT)
- `invoices`：user_id、file_id、invoice_number(唯一)、invoice_type(专票/普票/数电票)、seller_name、seller_tax_no、buyer_name、buyer_tax_no、buyer_type(个人/企业)、invoice_date、amount、tax_amount、total_amount、tax_rate、items_json、status(valid / warning / invalid / duplicate)、issues_json、voucher_id
- `vouchers`：user_id、voucher_no(按年连续，如 记-2026-0001)、voucher_date、summary、source(agent / manual)、invoice_id、status(active / void)、void_reason、remark、created_by
- `voucher_lines`：voucher_id、line_no、summary、account_code、account_name、debit、credit DECIMAL(18,2)
- `rules`：code(R01…)、name、keywords(JSON)、conditions、debit_account、credit_account、tax_note、basis、description、is_active、version
- `account_chart`：code(唯一)、name、category、direction、parent_code
- `knowledge_docs`：title、doc_type(rule / knowledge)、content、document_id(向量库)、uploaded_by

## 目录结构
```
VoucherSmith/
├── README.md  .gitignore  .env.example
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py  settings.py
│   │   ├── core/        deps.py(current_user_id)  password.py
│   │   ├── db/          base.py  models.py  session.py  init_db.py
│   │   ├── schemas/     auth  session  chat  voucher  invoice
│   │   ├── api/         auth  sessions  chat  vouchers  files
│   │   ├── agent/       factory.py  system_prompt.py  toolkit.py(注册工具与分组)  events.py(AgentEvent→SSE)
│   │   │   └── tools/   invoice_tools  voucher_tools  rule_tools  file_tools
│   │   ├── services/
│   │   │   ├── invoice/   pdf_text.py  ocr.py  extract.py  validate.py  duplicate.py
│   │   │   ├── voucher/   voucher_service.py(校验/编号/落库)
│   │   │   ├── rules/     rule_service.py
│   │   │   └── rag/       knowledge.py  embedding.py(← 留空 embed 方法)
│   │   └── seed_data/   accounts.py  business_rules.py  knowledge_docs.py
│   └── tests/
└── frontend/src/
    ├── api/  auth/  pages/(Login · Chat · Vouchers)
    ├── components/chat/   SessionList · MessageList · VoucherCard · ConfirmDialog · ChatInput
    └── components/voucher/ VoucherTable · VoucherForm
```

## Agent 工具与 Toolkit 设计
**`agent/toolkit.py`**：`build_toolkit(user_role: str) -> Toolkit`
- `basic` 组（所有用户）：`parse_invoice`、`read_file`、`create_voucher`、`update_voucher`、`void_voucher`
- `basic` 组 + RAG（embedding 已配置时）：`await rag_middleware.list_tools()` 加入，得到 `search_knowledge`
- `rule_admin` 组（仅 premium）：`import_rules`（ToolBase 子类，ASK）

| 工具 | 定义方式 | 权限 | 作用 |
|---|---|---|---|
| `parse_invoice(file_id)` | FunctionTool, state_injected | 自动 | 解析 + 校验 + 查重，保存发票记录，返回结果与问题列表 |
| `read_file(file_id)` | FunctionTool, state_injected | 自动 | 返回文件提取文本，用于判断是否为规则文件 |
| `create_voucher(invoice_id, lines, rule_codes, remark)` | FunctionTool, state_injected | 自动 | 校验平衡/科目/金额后落库，返回凭证号与链接 |
| `update_voucher(voucher_id, lines, remark)` | FunctionTool, state_injected | 自动 | 修改未作废凭证 |
| `void_voucher(voucher_id, reason)` | FunctionTool, state_injected | 自动 | 作废凭证 |
| `import_rules(file_id, change_summary)` | ToolBase 子类 | ASK | 替换规则 + 更新向量库 |
| `search_knowledge(query)` | RAGMiddleware 提供 | 自动 | 检索规则与知识 |

每个工具内部通过 `_agent_state.session_id → sessions.user_id` 确定当前用户，所有查询都带 `user_id` 条件。

## 核心流程
**发票 → 凭证**
1. 前端上传文件 `POST /files`（X-User-Id）→ 返回 file_id；发送消息时带 file_ids
2. 后端把「用户上传了 xxx.pdf（file_id）」作为用户消息交给 Agent
3. Agent 调 `parse_invoice(file_id)`：读文本层 → 不足则 OCR → 用 AgentScope `structured_schema` 让 DeepSeek 抽取字段 → 程序校验 → 查重 → 落 `invoices` → 返回结构化结果与问题列表
4. 状态为 invalid / duplicate 时 Agent 只解释问题、不生成凭证；否则 Agent 依据系统提示中的规则选科目，调 `create_voucher(invoice_id, lines, rule_codes)`
5. 后端校验：借贷平衡、科目存在且为末级、合计 = 发票价税合计、凭证号取号 → 落库
6. 回复：凭证卡片（分录表）+ 所依据规则及原因 + 链接 `/vouchers/{id}`

**发票校验清单（程序执行）**：金额 + 税额 = 价税合计（容差 0.01）、税额 = 金额 × 税率、必填字段齐全、开票日期不晚于今天、发票号码重复、个人抬头 → 警告（不可抵扣进项税、一般不得税前扣除）

**知识问答**：Agent 调 `search_knowledge` → 回答并附来源。embedding 未配置时不挂载该中间件，系统提示中说明仅按内置规则回答

**规则替换**：Agent 调 `read_file(file_id)` 判断是否规则内容 → 高级用户可调 `import_rules(file_id, change_summary)`（ASK）→ 前端弹确认框展示将替换/新增的规则 → 用户确认 → 更新 `rules`、重新写入向量库 → 普通用户没有该工具，Agent 说明为高级功能

## 内置种子数据
- 账号：`demo / demo123`（普通）、`premium / premium123`（高级）
- 科目表：企业会计准则常用科目约 40 个（1001 库存现金、1002 银行存款、1221 其他应收款、1405 库存商品、1601 固定资产、2202 应付账款、2221 应交税费、2211 应付职工薪酬、2241 其他应付款、6001 主营业务收入、6601 销售费用、6602 管理费用、6603 财务费用 等，含二级明细）
- 业务规则 16 条（结构化，含关键词、借贷科目、税务提示、政策依据）：差旅住宿、差旅交通、市内交通、业务招待、办公用品、办公设备(≥5000 入固定资产)、低值易耗品、通讯费、水电费、房屋租赁、培训会议、咨询服务、广告宣传、员工福利、快递物流、其他(需复核)
- 知识文档约 10 篇：发票种类与效力、税前扣除凭证管理办法要点、业务招待费/福利费/广告费扣除限额、新租赁准则要点、借贷记账法与凭证规范、个人抬头发票处理、进项税抵扣条件
- 规则摘要直接写入系统提示（保证 embedding 未配置时也能选规则），全文进向量库用于问答引用

## 接口
| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 账号密码 → 用户信息（无 token） |
| POST/GET | `/api/sessions` | 新建 / 列表（X-User-Id） |
| GET | `/api/sessions/{id}/messages` | 历史消息（校验归属） |
| POST | `/api/sessions/{id}/messages` | 发送消息，SSE 返回事件流 |
| POST | `/api/sessions/{id}/confirm` | 确认/拒绝工具调用，SSE 续流 |
| POST | `/api/files` | 上传文件 |
| GET/POST/PUT/DELETE | `/api/vouchers` | 列表(分页/筛选)、新增、修改、作废（软删除） |

## 实施步骤
1. 骨架：`git init`、`.gitignore`、`.env.example`、`settings.py`、`pyproject.toml` 并安装依赖；Vite 初始化前端并安装依赖
2. 数据层：async SQLAlchemy 模型、`init_db.py`（建表 + 种子数据）
3. 登录与用户：login 接口、密码哈希（标准库 pbkdf2）、`X-User-Id` 依赖与归属校验
4. 文件与发票：上传接口、PyMuPDF 文本层、RapidOCR 兜底、DeepSeek 结构化抽取、校验、查重
5. 规则与凭证：种子数据、规则服务、凭证校验/取号/CRUD 接口
6. Agent：系统提示、`toolkit.py`、工具函数、工厂、SSE chat 接口、状态与消息持久化、会话级互斥锁
7. RAG：`knowledge.py`（解析 → 分块 → 入库 → 检索）、`embedding.py` 留空、`import_rules`（ASK）
8. 前端：登录页、对话页（会话列表、流式渲染、工具步骤、凭证卡片、确认弹窗、上传）、凭证列表页
9. 收尾：单元测试、`tsc` + `vite build`、README

## 验证
- 单元测试（pytest）：发票金额校验、凭证借贷平衡与取号、规则关键词匹配、Toolkit 注册结果（basic 组含 5 个工具，premium 多出 `rule_admin` 组）
- 接口测试：登录、user A 不能访问 user B 的会话/凭证（403）、SSE 事件流（用桩模型替换 DeepSeek）、凭证 CRUD。测试用内存 SQLite 跑同一套 async ORM 代码，业务库仍为 MySQL 8.0
- 前端：`tsc --noEmit` + `vite build` 通过
- 端到端（需你补 MySQL 与 API key）：登录 → 上传发票 → 得到凭证卡片 → 打开凭证列表 → 修改/作废；上传规则文件 → 弹确认 → 替换

## README 内容
项目简介、架构图、目录结构、技术栈、数据模型、Agent 工具与 Toolkit 分组说明、业务规则说明、启动步骤（建库 SQL、填写 `.env`、安装依赖、初始化数据、启动前后端）、账号与使用流程、embedding 填入位置、常见问题

## 本期不做
token/JWT、账簿与报表、税务平台真伪查验、图片格式发票、多账套、Alembic 迁移