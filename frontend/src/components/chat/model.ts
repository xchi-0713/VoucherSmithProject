import type { AgentEvent, ContentBlock, ToolCallPayload, Voucher } from '../../api/types'

// 统一的渲染模型：历史消息块 与 流式事件 都转换成 RenderItem 列表

export type ToolState = 'running' | 'success' | 'error' | 'denied' | 'interrupted' | 'asking'

export interface ToolStep {
  id: string
  name: string
  input: string
  output: string
  state: ToolState
}

export type RenderItem =
  | { kind: 'text'; id: string; text: string }
  | { kind: 'thinking'; id: string; text: string }
  | { kind: 'tool'; id: string; step: ToolStep }
  | { kind: 'voucher'; id: string; voucher: Voucher }

export const TOOL_LABELS: Record<string, string> = {
  parse_invoice: '解析发票',
  read_file: '读取文件',
  create_voucher: '生成凭证',
  update_voucher: '修改凭证',
  void_voucher: '作废凭证',
  import_rules: '导入业务规则',
  search_knowledge: '检索知识库',
  GenerateStructuredOutput: '整理结构化结果',
}

export const VOUCHER_TOOLS = new Set(['create_voucher', 'update_voucher', 'void_voucher'])

export function toolLabel(name: string) {
  return TOOL_LABELS[name] ?? name
}

function outputText(output: ToolStep['output'] | Array<{ type: string; text?: string }>): string {
  if (typeof output === 'string') return output
  return (output ?? []).map((b) => b.text ?? '').join('')
}

/** 从工具输出中尝试解析凭证对象 */
export function extractVoucher(name: string, output: string): Voucher | null {
  if (!VOUCHER_TOOLS.has(name) || !output) return null
  try {
    const data = JSON.parse(output) as { voucher?: Voucher }
    return data?.voucher ?? null
  } catch {
    return null
  }
}

/** 历史消息的 content blocks → RenderItem[] */
export function blocksToItems(blocks: ContentBlock[]): RenderItem[] {
  const items: RenderItem[] = []
  const calls = new Map<string, ToolStep>()
  for (const b of blocks) {
    switch (b.type) {
      case 'text':
        if (b.text) items.push({ kind: 'text', id: b.id ?? `t${items.length}`, text: b.text })
        break
      case 'thinking':
        if (b.thinking) items.push({ kind: 'thinking', id: b.id ?? `k${items.length}`, text: b.thinking })
        break
      case 'tool_call': {
        const step: ToolStep = {
          id: b.id,
          name: b.name,
          input: b.input ?? '',
          output: '',
          state: b.state === 'asking' ? 'asking' : 'running',
        }
        calls.set(b.id, step)
        items.push({ kind: 'tool', id: b.id, step })
        break
      }
      case 'tool_result': {
        const text = outputText(b.output)
        const existing = calls.get(b.id)
        const state = normalizeState(b.state)
        if (existing) {
          existing.output = text
          existing.state = state
        } else {
          const step: ToolStep = { id: b.id, name: b.name, input: '', output: text, state }
          items.push({ kind: 'tool', id: b.id, step })
        }
        const v = extractVoucher(b.name, text)
        if (v) items.push({ kind: 'voucher', id: `v-${b.id}`, voucher: v })
        break
      }
      default:
        break
    }
  }
  return items
}

function normalizeState(s: string | undefined): ToolState {
  const u = (s ?? '').toUpperCase()
  if (u === 'SUCCESS') return 'success'
  if (u === 'ERROR') return 'error'
  if (u === 'DENIED') return 'denied'
  if (u === 'INTERRUPTED') return 'interrupted'
  if (u === 'ASKING') return 'asking'
  return 'running'
}

export interface StreamState {
  items: RenderItem[]
  confirm: ToolCallPayload[] | null
  replyId: string | null
  error: string | null
  done: boolean
}

export const initialStream: StreamState = { items: [], confirm: null, replyId: null, error: null, done: false }

function findToolIndex(items: RenderItem[], id: string) {
  for (let i = items.length - 1; i >= 0; i--) {
    if (items[i].kind === 'tool' && items[i].id === id) return i
  }
  return -1
}

/** 流式事件 → 更新 StreamState（返回新对象） */
export function reduceEvent(prev: StreamState, ev: AgentEvent): StreamState {
  const items = prev.items.slice()
  switch (ev.type) {
    case 'REPLY_START':
      return { ...prev, replyId: ev.reply_id }
    case 'TEXT_BLOCK_START':
      items.push({ kind: 'text', id: ev.block_id, text: '' })
      break
    case 'TEXT_BLOCK_DELTA': {
      const idx = items.findIndex((i) => i.kind === 'text' && i.id === ev.block_id)
      if (idx >= 0) {
        const it = items[idx]
        if (it.kind === 'text') items[idx] = { kind: 'text', id: it.id, text: it.text + ev.delta }
      } else items.push({ kind: 'text', id: ev.block_id, text: ev.delta })
      break
    }
    case 'THINKING_BLOCK_START':
      items.push({ kind: 'thinking', id: ev.block_id, text: '' })
      break
    case 'THINKING_BLOCK_DELTA': {
      const idx = items.findIndex((i) => i.kind === 'thinking' && i.id === ev.block_id)
      if (idx >= 0) {
        const it = items[idx]
        if (it.kind === 'thinking') items[idx] = { kind: 'thinking', id: it.id, text: it.text + ev.delta }
      } else items.push({ kind: 'thinking', id: ev.block_id, text: ev.delta })
      break
    }
    case 'TOOL_CALL_START':
      items.push({
        kind: 'tool',
        id: ev.tool_call_id,
        step: { id: ev.tool_call_id, name: ev.tool_call_name, input: '', output: '', state: 'running' },
      })
      break
    case 'TOOL_CALL_DELTA': {
      const idx = findToolIndex(items, ev.tool_call_id)
      if (idx >= 0) {
        const it = items[idx]
        if (it.kind === 'tool') items[idx] = { kind: 'tool', id: it.id, step: { ...it.step, input: it.step.input + ev.delta } }
      }
      break
    }
    case 'TOOL_RESULT_START': {
      let idx = findToolIndex(items, ev.tool_call_id)
      if (idx < 0) {
        items.push({
          kind: 'tool',
          id: ev.tool_call_id,
          step: { id: ev.tool_call_id, name: ev.tool_call_name, input: '', output: '', state: 'running' },
        })
        idx = items.length - 1
      }
      const it = items[idx]
      if (it.kind === 'tool') items[idx] = { kind: 'tool', id: it.id, step: { ...it.step, name: ev.tool_call_name } }
      break
    }
    case 'TOOL_RESULT_TEXT_DELTA': {
      const idx = findToolIndex(items, ev.tool_call_id)
      if (idx >= 0) {
        const it = items[idx]
        if (it.kind === 'tool') items[idx] = { kind: 'tool', id: it.id, step: { ...it.step, output: it.step.output + ev.delta } }
      }
      break
    }
    case 'TOOL_RESULT_END': {
      const idx = findToolIndex(items, ev.tool_call_id)
      if (idx >= 0) {
        const it = items[idx]
        if (it.kind === 'tool') {
          const state = normalizeState(ev.state)
          items[idx] = { kind: 'tool', id: it.id, step: { ...it.step, state } }
          const v = extractVoucher(it.step.name, it.step.output)
          if (v) items.push({ kind: 'voucher', id: `v-${ev.tool_call_id}`, voucher: v })
        }
      }
      break
    }
    case 'REQUIRE_USER_CONFIRM':
      return { ...prev, items, confirm: ev.tool_calls, replyId: ev.reply_id }
    case 'ERROR':
      return { ...prev, items, error: ev.message, done: true }
    case 'DONE':
      return { ...prev, items, done: true }
    default:
      return prev
  }
  return { ...prev, items }
}

export function prettyInput(input: string): string {
  try {
    return JSON.stringify(JSON.parse(input), null, 2)
  } catch {
    return input
  }
}
