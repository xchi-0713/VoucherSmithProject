import { Empty, Typography } from 'antd'
import { RobotOutlined, UserOutlined, FileTextOutlined } from '@ant-design/icons'
import type { MessageInfo, FileInfo } from '../../api/types'
import RenderItems from './RenderItems'
import { blocksToItems, type StreamState } from './model'

interface Props {
  messages: MessageInfo[]
  pendingFiles: FileInfo[]
  streaming: StreamState | null
}

function Welcome() {
  return (
    <div className="welcome">
      <Typography.Title level={4} style={{ marginTop: 24 }}>
        你好，我是 VoucherSmith 👋
      </Typography.Title>
      <Typography.Paragraph type="secondary">
        我可以根据你上传的发票自动生成记账凭证，并说明依据的业务规则；也可以解答凭证、税务和报销相关的问题。
      </Typography.Paragraph>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
        {[
          { icon: '🧾', title: '上传发票生成凭证', desc: '把发票 PDF 拖到输入框，我会解析、校验金额、查重并生成凭证' },
          { icon: '🔍', title: '说明生成依据', desc: '每张凭证都会注明使用的规则编号、分录逻辑和税务提示' },
          { icon: '⚠️', title: '发现发票问题', desc: '金额不平、重复报销、个人抬头等问题会及时提醒' },
          { icon: '📚', title: '凭证与税务问答', desc: '例如：业务招待费的税前扣除限额是多少？' },
        ].map((c) => (
          <div key={c.title} style={{ background: '#fff', border: '1px solid #f0f0f0', borderRadius: 10, padding: 14 }}>
            <div style={{ fontSize: 20 }}>{c.icon}</div>
            <div style={{ fontWeight: 600, margin: '6px 0' }}>{c.title}</div>
            <div style={{ fontSize: 13, color: 'rgba(0,0,0,0.65)' }}>{c.desc}</div>
          </div>
        ))}
      </div>
      <Typography.Paragraph type="secondary" style={{ fontSize: 13, marginTop: 16 }}>
        高级用户还可以上传业务规则文件（PDF / Word / Markdown），经确认后替换系统规则。
      </Typography.Paragraph>
    </div>
  )
}

export default function MessageList({ messages, pendingFiles, streaming }: Props) {
  if (!messages.length && !pendingFiles.length && !streaming) return <Welcome />
  return (
    <>
      {messages.map((m) => (
        <div key={m.id} className={`msg-row ${m.role}`}>
          <div
            className="msg-avatar"
            style={{ background: m.role === 'user' ? '#1668dc' : '#13c2c2' }}
          >
            {m.role === 'user' ? <UserOutlined /> : <RobotOutlined />}
          </div>
          <div className="msg-content">
            {m.role === 'user' ? (
              <div className="msg-bubble-user">
                {m.file_ids?.length ? (
                  <div className="file-chip">
                    <FileTextOutlined /> 已上传 {m.file_ids.length} 个文件
                  </div>
                ) : null}
                {m.content
                  .filter((b) => b.type === 'text')
                  .map((b) => (b.type === 'text' ? b.text : ''))
                  .join('\n')
                  .replace(/\[用户已上传文件\][^\n]*/g, '')
                  .trim() || '（上传了文件）'}
              </div>
            ) : (
              <div className="msg-bubble-assistant">
                <RenderItems items={blocksToItems(m.content)} />
              </div>
            )}
          </div>
        </div>
      ))}
      {pendingFiles.length ? (
        <div className="msg-row user">
          <div className="msg-avatar" style={{ background: '#1668dc' }}>
            <UserOutlined />
          </div>
          <div className="msg-content">
            <div className="msg-bubble-user">
              {pendingFiles.map((f) => (
                <div key={f.id} className="file-chip">
                  <FileTextOutlined /> {f.original_name}
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}
      {streaming ? (
        <div className="msg-row assistant">
          <div className="msg-avatar" style={{ background: '#13c2c2' }}>
            <RobotOutlined />
          </div>
          <div className="msg-content">
            <div className="msg-bubble-assistant">
              {streaming.items.length ? (
                <RenderItems items={streaming.items} />
              ) : streaming.error ? null : (
                <Typography.Text type="secondary">正在思考…</Typography.Text>
              )}
              {streaming.error && (
                <Typography.Paragraph type="danger" style={{ marginTop: 8 }}>
                  {streaming.error}
                </Typography.Paragraph>
              )}
            </div>
          </div>
        </div>
      ) : null}
      {!messages.length && !pendingFiles.length && !streaming ? <Empty description="开始新的对话" /> : null}
    </>
  )
}
