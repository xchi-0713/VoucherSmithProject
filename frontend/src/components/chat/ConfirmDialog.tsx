import { Alert, Modal, Space, Tag, Typography } from 'antd'
import type { ToolCallPayload } from '../../api/types'
import { prettyInput, toolLabel } from './model'

interface Props {
  open: boolean
  toolCalls: ToolCallPayload[]
  loading: boolean
  onConfirm: () => void
  onCancel: () => void
}

export default function ConfirmDialog({ open, toolCalls, loading, onConfirm, onCancel }: Props) {
  const tc = toolCalls[0]
  const parsed = (() => {
    try {
      return JSON.parse(tc?.input ?? '{}') as Record<string, unknown>
    } catch {
      return {}
    }
  })()
  const replaced = Array.isArray(parsed.replaced) ? (parsed.replaced as string[]) : []
  const added = Array.isArray(parsed.added) ? (parsed.added as string[]) : []

  return (
    <Modal
      open={open}
      title={
        <Space>
          <Tag color="orange">需要确认</Tag>
          {tc ? toolLabel(tc.name) : '操作确认'}
        </Space>
      }
      okText="确认替换"
      cancelText="取消"
      confirmLoading={loading}
      onOk={onConfirm}
      onCancel={onCancel}
      maskClosable={false}
    >
      {tc?.name === 'import_rules' ? (
        <>
          <Alert
            type="warning"
            showIcon
            message="即将用上传的文件替换 / 新增业务规则"
            description="替换后，之后生成的凭证将按新规则处理。已有凭证不受影响。"
            style={{ marginBottom: 12 }}
          />
          <Typography.Paragraph>
            <strong>变更说明：</strong>
            {(parsed.change_summary as string) ?? '（无）'}
          </Typography.Paragraph>
          {replaced.length > 0 && (
            <Typography.Paragraph>
              <strong>将替换：</strong>
              <br />
              {replaced.join('、')}
            </Typography.Paragraph>
          )}
          {added.length > 0 && (
            <Typography.Paragraph>
              <strong>将新增：</strong>
              <br />
              {added.join('、')}
            </Typography.Paragraph>
          )}
        </>
      ) : (
        <pre style={{ maxHeight: 300, overflow: 'auto', background: '#fafafa', padding: 12, borderRadius: 8 }}>
          {prettyInput(tc?.input ?? '')}
        </pre>
      )}
    </Modal>
  )
}
