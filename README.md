# VoucherSmith —— 对话式凭证智能体

基于 **AgentScope 2.0** 的会计凭证智能助手：登录后在对话页上传发票 PDF，智能体自动解析、校验金额、查重、依据业务规则生成记账凭证并说明依据；同时支持凭证与税务知识问答（RAG）；高级用户可上传业务规则文件，经确认后替换系统规则。

## 功能

| 功能 | 说明 |
|---|---|
| 发票生成凭证 | 上传发票 PDF → 提取字段 → 校验（金额勾稽、税率、必填、日期、查重）→ 匹配业务规则 → 生成凭证（分录卡片 + 规则依据 + 跳转链接） |
| 发票问题提示 | 金额+税额≠价税合计、重复上传、个人抬头（不得抵扣）等问题分级提示 |
| 知识问答 | 凭证、税务、报销知识，基于向量检索（RAG）回答并附来源 |
| 凭证列表 | 增删改查：列表（筛选/分页）、修改分录、作废（软删除）、手工新增 |
| 规则替换（高级用户） | 上传规则文件 → 智能体整理变更 → 弹确认框 → 确认后替换规则并更新向量库 |

## 技术栈

- **后端**：Python 3.13 · FastAPI · AgentScope 2.0.13（DeepSeek 对话模型 + Toolkit 工具 + HITL 人工确认）· SQLAlchemy 2.0 (async) · MySQL 8.0 · MilvusLite（本地向量库）· pypdfium2（PDF 文本层）· RapidOCR（扫描件兜底，可选）
- **前端**：React 19 · TypeScript · Vite · Ant Design 5 · SSE 流式渲染

## 架构

```
前端 React(Vite, :5173)  ──HTTP + SSE──▶  FastAPI(:8000)
                                            ├─ api/        auth · sessions · chat(SSE) · vouchers · files
                                            ├─ agent/       factory · system_prompt · toolkit · runner
                                            │                 └─ tools/  发票/凭证/规则/文件工具
                                            ├─ services/   invoice(解析/校验/OCR) · voucher · rules · rag
                                            ├─ db/         SQLAlchemy 模型 + init_db(建表+种子)
                                            └─ settings.py ← .env
MySQL 8.0（业务数据）        backend/data/vectors.db（MilvusLite 向量库）        backend/uploads/（上传文件）
```

**Agent 工作流**：用户消息（含 file_id）→ `reply_stream` 流式执行 → DeepSeek 按系统提示中的 16 条业务规则 + 54 个末级科目决策 → 调工具（parse_invoice / create_voucher / search_knowledge / import_rules…）→ SSE 事件流推给前端渲染（文本 / 工具步骤 / 凭证卡片 / 确认弹窗）。会话状态（AgentState）与消息序列化存 MySQL，跨请求恢复。

**权限**：登录不签发 token；前端保存用户信息，所有业务请求带 `X-User-Id` 请求头，后端对会话/凭证/发票逐一校验归属，越权返回 403。

## 目录结构

```
VoucherSmith/
├── .env                        # 配置（API Key、数据库密码）——需自己创建
├── .env.example                # 配置模板
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py             # FastAPI 入口（lifespan：建表+种子+RAG索引）
│   │   ├── settings.py         # 读 .env；也支持直接把值写在这里
│   │   ├── core/               # deps.py(X-User-Id 校验) · password.py
│   │   ├── db/                 # models · session · init_db（建表+种子）
│   │   ├── schemas/            # Pydantic 模型
│   │   ├── api/                # auth · sessions · chat(SSE) · vouchers · files
│   │   ├── agent/
│   │   │   ├── factory.py      # 构建 Agent（模型+工具+RAG+状态）
│   │   │   ├── system_prompt.py# 系统提示（规则与科目动态注入）
│   │   │   ├── toolkit.py      # 工具注册与分组（rule_admin 组仅高级用户）
│   │   │   ├── runner.py       # 流式执行 + 状态/消息持久化 + 确认恢复
│   │   │   └── tools/          # parse_invoice · create_voucher · import_rules(需确认) · read_file …
│   │   ├── services/
│   │   │   ├── invoice/        # pdf_text · ocr · extract(DeepSeek结构化抽取) · validate(校验) 
│   │   │   ├── voucher/        # 借贷平衡校验 · 取号 · 落库
│   │   │   ├── rules/          # 规则匹配
│   │   │   └── rag/            # knowledge.py(MilvusLite+KnowledgeBase) · embedding.py(百炼)
│   │   └── seed_data/          # 科目表(54) · 业务规则(16) · 知识文档(10)
│   └── tests/                  # pytest（内存 SQLite，不依赖外部服务）
└── frontend/
    └── src/
        ├── api/                # client.ts(fetch+SSE) · types.ts
        ├── auth/               # 登录态
        ├── pages/              # Login · Chat · Vouchers
        └── components/chat/    # 消息流 · 工具步骤 · 凭证卡片 · 确认弹窗 · 会话列表
```

## 启动步骤

### 0. 前置条件

- Python 3.13（项目根目录已有 `.venv/`，依赖已装齐）
- MySQL 8.0 已启动
- Node.js（前端构建用，已装）
- 已申请：DeepSeek API Key（对话模型）、阿里云百炼 API Key（embedding）

### 1. 配置 .env

项目根目录创建 `.env`（参考 `.env.example`），或在 `backend/app/settings.py` 中直接填写默认值（当前项目即采用此方式）：

```ini
DEEPSEEK_API_KEY=sk-xxx
DEEPSEEK_MODEL=deepseek-v4-pro

# 百炼 embedding（OpenAI 兼容接口）
EMBEDDING_API_KEY=sk-xxx
EMBEDDING_MODEL=text-embedding-v3
EMBEDDING_BASE_URL=https://xxx.maas.aliyuncs.com/compatible-mode/v1

MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=你的密码
MYSQL_DB=vouchersmith
```

### 2. 建库（首次）

```sql
CREATE DATABASE IF NOT EXISTS vouchersmith DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 3. 启动后端（:8000）

```bash
cd VoucherSmith
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
```

首次启动会自动：建表 → 写入种子数据（账号、54 个科目、16 条规则、10 篇知识文档）→ 向量化知识文档（首次约 1~2 分钟）。看到 `Application startup complete` 即就绪。

验证：浏览器打开 http://127.0.0.1:8000/api/health ，返回 `"status":"ok","model_configured":true,"rag_enabled":true` 为正常。

### 4. 启动前端（:5173）

```bash
cd VoucherSmith/frontend
npm run dev
```

打开 http://localhost:5173 即可使用（Vite 已把 `/api` 代理到 8000）。

### 5. 登录

| 账号 | 密码 | 角色 |
|---|---|---|
| demo | demo123 | 普通用户 |
| premium | premium123 | 高级用户（可上传替换业务规则） |

### 6. 使用流程

1. 登录 → 进入对话页（首页有功能提示）
2. 点输入框旁"上传文件"或直接拖拽发票 PDF → 发送
3. 智能体流式展示：解析发票 → 校验结论 → 凭证卡片（分录 + 依据规则）→ 凭证链接
4. 点"查看凭证"进入凭证列表页，可修改、作废
5. 高级用户：上传规则文件（PDF/Word/Markdown）→ 智能体整理变更 → 确认弹窗 → 替换

## 常用命令

```bash
# 后端测试（13 个，内存 SQLite，不依赖 MySQL/DeepSeek）
cd backend && ../.venv/bin/python -m pytest tests/ -q

# 前端类型检查与构建
cd frontend && npx tsc -b && npm run build
```

## 数据重置（清空测试数据）

```bash
cd VoucherSmith
.venv/bin/python - <<'EOF'
import asyncio
from sqlalchemy import text
async def main():
    from sqlalchemy.ext.asyncio import create_async_engine
    eng = create_async_engine("mysql+aiomysql://root:密码@127.0.0.1:3306/vouchersmith?charset=utf8mb4")
    async with eng.begin() as c:
        await c.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for t in ["messages","voucher_lines","invoices","files","sessions","vouchers",
                  "knowledge_docs","rules","account_chart","counters","users"]:
            await c.execute(text(f"DELETE FROM `{t}`"))
        for t in ["users","sessions","files","invoices","vouchers","messages"]:
            await c.execute(text(f"ALTER TABLE `{t}` AUTO_INCREMENT = 1"))
        await c.execute(text("SET FOREIGN_KEY_CHECKS=1"))
    await eng.dispose()
    print("已清空")
asyncio.run(main())
EOF
rm -rf backend/uploads backend/data   # 同时清掉上传文件与向量库
```

重启后端会自动重建种子数据。

## 常见问题（FAQ）

**Q1：启动日志提示 `RAG 未启用`？**
`settings.py` 里 `embedding_api_key` / `embedding_base_url` 没填。embedding 走百炼 OpenAI 兼容接口（`OpenAIEmbeddingModel`），不能换成 `DashScopeEmbeddingModel`——后者走 DashScope 原生协议，与工作空间 compatible-mode 端点不兼容。

**Q2：上传发票提示"无法识别文本"？**
扫描件 PDF 无文本层时需要 OCR。当前环境的 rapidocr 依赖 cv2，cv2 与 NumPy 2.x 存在编译兼容问题（`_ARRAY_API not found`），OCR 暂不可用。解决办法二选一：
- `pip install "numpy<2"`（可能影响其他包，需自行验证）；
- 上传带文本层的电子发票 PDF（数电票下载的 PDF 都带文本层），无需 OCR。

**Q3：为什么凭证必须用末级科目？**
系统内置科目表带层级（如 6602 管理费用 → 660201 差旅费），只有末级可记账，`create_voucher` 与手工新增都会校验拒绝非末级科目。

**Q4：发票重复上传会怎样？**
按发票号码 + 文件哈希查重，重复上传不生成新凭证，会提示原上传时间与凭证链接。

**Q5：个人抬头发票能生成凭证吗？**
能，但状态为 warning：凭证按价税合计全额计入费用，回复中会提示"进项税不得抵扣、一般不得税前扣除"。

**Q6：借方/贷方合计不等于价税合计？**
`create_voucher` 会拒绝并返回具体差额，模型会自动修正重试；手工新增则直接 422 报错。

**Q7：怎么改业务规则？**
高级用户（premium）在对话中上传规则文件并按提示确认替换；或直接改 `backend/app/seed_data/business_rules.py` 后重置数据（见"数据重置"）。

**Q8：换 MySQL 地址/密码后不生效？**
配置读取顺序：环境变量 > `.env` > `settings.py` 默认值。检查是否被环境变量或 `.env` 覆盖。

## 当前已知限制

- OCR（扫描件）因 cv2/NumPy 兼容问题暂不可用（见 Q2）
- 图片格式发票（jpg/png）暂不支持，仅支持 PDF
- 不做税务平台真伪查验，仅做字段与金额逻辑校验
- 一个会话同一时刻只能处理一条消息（服务端会话锁）
