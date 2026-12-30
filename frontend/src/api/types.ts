// 与后端 schemas 对应的类型定义

export interface UserInfo {
  id: number
  username: string
  full_name: string
  role: 'user' | 'premium' | string
}

export interface SessionInfo {
  id: number
  title: string
  pending_confirm: boolean
  created_at: string | null
  updated_at: string | null
}

export interface FileInfo {
  id: number
  original_name: string
  size_bytes: number
  kind: string
  content_type: string
}

// ---------- AgentScope 内容块（历史消息） ----------
export interface TextBlock {
  type: 'text'
  id?: string
  text: string
}
export interface ThinkingBlock {
  type: 'thinking'
  id?: string
  thinking: string
}
export interface ToolCallBlock {
  type: 'tool_call'
  id: string
  name: string
  input: string
  state?: string
}
export interface ToolResultBlock {
  type: 'tool_result'
  id: string
  name: string
  output: string | Array<{ type: string; text?: string }>
  state: string
}
export type ContentBlock = TextBlock | ThinkingBlock | ToolCallBlock | ToolResultBlock

export interface MessageInfo {
  id: number
  msg_id: string
  role: 'user' | 'assistant' | 'system'
  content: ContentBlock[]
  file_ids: number[]
  created_at: string | null
}

// ---------- SSE 事件 ----------
export interface ToolCallPayload {
  type: 'tool_call'
  id: string
  name: string
  input: string
  state?: string
}

export interface ConfirmPayload {
  reply_id: string
  tool_calls: ToolCallPayload[]
}

export type AgentEvent =
  | { type: 'REPLY_START'; reply_id: string; session_id: string; name: string }
  | { type: 'REPLY_END'; reply_id: string }
  | { type: 'TEXT_BLOCK_START'; reply_id: string; block_id: string }
  | { type: 'TEXT_BLOCK_DELTA'; reply_id: string; block_id: string; delta: string }
  | { type: 'TEXT_BLOCK_END'; reply_id: string; block_id: string }
  | { type: 'THINKING_BLOCK_START'; reply_id: string; block_id: string }
  | { type: 'THINKING_BLOCK_DELTA'; reply_id: string; block_id: string; delta: string }
  | { type: 'THINKING_BLOCK_END'; reply_id: string; block_id: string }
  | { type: 'TOOL_CALL_START'; reply_id: string; tool_call_id: string; tool_call_name: string }
  | { type: 'TOOL_CALL_DELTA'; reply_id: string; tool_call_id: string; delta: string }
  | { type: 'TOOL_CALL_END'; reply_id: string; tool_call_id: string }
  | { type: 'TOOL_RESULT_START'; reply_id: string; tool_call_id: string; tool_call_name: string }
  | { type: 'TOOL_RESULT_TEXT_DELTA'; reply_id: string; tool_call_id: string; delta: string }
  | { type: 'TOOL_RESULT_END'; reply_id: string; tool_call_id: string; state: string }
  | ({ type: 'REQUIRE_USER_CONFIRM' } & ConfirmPayload)
  | { type: 'MODEL_CALL_START' | 'MODEL_CALL_END' | 'HINT_BLOCK' | 'EXCEED_MAX_ITERS' | 'CUSTOM'; reply_id?: string; [k: string]: unknown }
  | { type: 'DONE' }
  | { type: 'ERROR'; message: string; code?: string }

// ---------- 凭证 ----------
export interface VoucherLine {
  line_no?: number
  summary: string
  account_code: string
  account_name?: string
  debit: string
  credit: string
}

export interface Voucher {
  id: number
  voucher_no: string
  voucher_date: string | null
  summary: string
  status: 'active' | 'void' | string
  source: string
  rule_codes: string[]
  remark: string | null
  void_reason: string | null
  invoice_id: number | null
  total: string
  lines: VoucherLine[]
  created_at?: string | null
  updated_at?: string | null
}

export interface VoucherPage {
  total: number
  items: Voucher[]
}

export interface AccountInfo {
  code: string
  name: string
  category: string
  direction: string
  parent_code: string | null
  is_leaf: boolean
}
