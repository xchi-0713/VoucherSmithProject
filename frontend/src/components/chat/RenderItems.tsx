import { Tag, Typography } from 'antd'
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  LoadingOutlined,
  PauseCircleOutlined,
  StopOutlined,
} from '@ant-design/icons'
import ReactMarkdown from 'react-markdown'
import type { RenderItem, ToolStep } from './model'
import { prettyInput, toolLabel } from './model'
import VoucherCard from './VoucherCard'

function StepIcon({ state }: { state: ToolStep['state'] }) {
  switch (state) {
    case 'running':
      return <LoadingOutlined style={{ color: '#1668dc' }} />
    case 'success':
      return <CheckCircleOutlined style={{ color: '#52c41a' }} />
    case 'error':
      return <CloseCircleOutlined style={{ color: '#ff4d4f' }} />
    case 'denied':
    case 'interrupted':
      return <StopOutlined style={{ color: '#faad14' }} />
    case 'asking':
      return <PauseCircleOutlined style={{ color: '#faad14' }} />
    default:
      return null
  }
}

const STATE_TEXT: Record<ToolStep['state'], string> = {
  running: '执行中…',
  success: '完成',
  error: '失败',
  denied: '已拒绝',
  interrupted: '已中断',
  asking: '等待确认',
}

function ToolStepItem({ step }: { step: ToolStep }) {
  const title = toolLabel(step.name)
  // 解析发票成功时，把关键信息直接显示在标题后面
  let brief = ''
  if (step.name === 'parse_invoice' && step.state === 'success') {
    try {
      const d = JSON.parse(step.output) as { status?: string; invoice?: { invoice_number?: string; total_amount?: string } }
      brief = ` · ${d.invoice?.invoice_number ?? ''} · ¥${d.invoice?.total_amount ?? ''} · ${d.status}`
    } catch {
      /* ignore */
    }
  }
  return (
    <details className="tool-step">
      <summary>
        <StepIcon state={step.state} /> <strong>{title}</strong>
        <span style={{ color: 'rgba(0,0,0,0.45)' }}>
          {STATE_TEXT[step.state]}
          {brief}
        </span>
        <Tag style={{ marginLeft: 'auto', fontSize: 11, color: 'rgba(0,0,0,0.45)' }}>{step.name}</Tag>
      </summary>
      {step.input && (
        <pre>
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            输入
          </Typography.Text>
          {'\n'}
          {prettyInput(step.input)}
        </pre>
      )}
      {step.output && (
        <pre style={{ maxHeight: 200 }}>
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            输出
          </Typography.Text>
          {'\n'}
          {(() => {
            try {
              return JSON.stringify(JSON.parse(step.output), null, 2)
            } catch {
              return step.output
            }
          })()}
        </pre>
      )}
    </details>
  )
}

export default function RenderItems({ items }: { items: RenderItem[] }) {
  return (
    <>
      {items.map((item) => {
        switch (item.kind) {
          case 'text':
            return (
              <div key={item.id} className="markdown-body">
                <ReactMarkdown>{item.text}</ReactMarkdown>
              </div>
            )
          case 'thinking':
            return (
              <details key={item.id} className="thinking-block">
                <summary>思考过程</summary>
                {item.text}
              </details>
            )
          case 'tool':
            return <ToolStepItem key={item.id} step={item.step} />
          case 'voucher':
            return <VoucherCard key={item.id} voucher={item.voucher} compact />
          default:
            return null
        }
      })}
    </>
  )
}
