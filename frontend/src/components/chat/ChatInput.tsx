import { App as AntApp, Button, Space, Tag, Tooltip, Typography } from 'antd'
import { LinkOutlined, PaperClipOutlined, SendOutlined, CloseOutlined, LoadingOutlined } from '@ant-design/icons'
import { useRef, useState, type ReactNode } from 'react'
import { uploadFile } from '../../api/client'
import type { FileInfo } from '../../api/types'

interface Props {
  disabled?: boolean
  pendingFiles: FileInfo[]
  onFilesChange: (files: FileInfo[]) => void
  onSend: (text: string) => void
  sessionId: number | null
}

const ACCEPT = '.pdf,.txt,.md,.docx,.csv,.json'

export default function ChatInput({ disabled, pendingFiles, onFilesChange, onSend, sessionId }: Props) {
  const { message } = AntApp.useApp()
  const [text, setText] = useState('')
  const [uploading, setUploading] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleFiles = async (list: FileList | File[]) => {
    const files = Array.from(list)
    if (!files.length) return
    setUploading(true)
    const ok: FileInfo[] = []
    try {
      for (const f of files) {
        try {
          ok.push(await uploadFile(f, sessionId ?? undefined))
        } catch (e) {
          message.error(`${f.name}：${(e as Error).message}`)
        }
      }
      onFilesChange([...pendingFiles, ...ok])
    } finally {
      setUploading(false)
    }
  }

  const send = () => {
    const t = text.trim()
    if (!t && !pendingFiles.length) return
    onSend(t)
    setText('')
    onFilesChange([])
  }

  return (
    <div
      className="chat-input"
      onDragOver={(e) => {
        e.preventDefault()
        setDragOver(true)
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(e) => {
        e.preventDefault()
        setDragOver(false)
        void handleFiles(e.dataTransfer.files)
      }}
    >
      {pendingFiles.length > 0 && (
        <div style={{ marginBottom: 8, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {pendingFiles.map((f) => (
            <Tag
              key={f.id}
              closable
              onClose={() => onFilesChange(pendingFiles.filter((x) => x.id !== f.id))}
              icon={<PaperClipOutlined />}
            >
              {f.original_name}
            </Tag>
          ))}
        </div>
      )}
      <div
        style={{
          border: `1px solid ${dragOver ? '#1668dc' : '#d9d9d9'}`,
          borderRadius: 10,
          background: dragOver ? '#f0f7ff' : '#fff',
          padding: 8,
        }}
      >
        <textarea
          value={text}
          disabled={disabled}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              send()
            }
          }}
          placeholder="输入问题，或拖拽 / 点击附件上传发票 PDF（Enter 发送，Shift+Enter 换行）"
          rows={3}
          style={{ width: '100%', border: 'none', outline: 'none', resize: 'none', fontSize: 14, background: 'transparent' }}
        />
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Space>
            <Button
              icon={uploading ? <LoadingOutlined /> : <PaperClipOutlined />}
              onClick={() => fileInputRef.current?.click()}
              disabled={disabled || uploading}
            >
              上传文件
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPT}
              multiple
              hidden
              onChange={(e) => {
                if (e.target.files) void handleFiles(e.target.files)
                e.target.value = ''
              }}
            />
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              支持发票 PDF、规则文件（PDF / Word / Markdown）
            </Typography.Text>
          </Space>
          <Button type="primary" icon={<SendOutlined />} onClick={send} disabled={disabled || uploading || (!text.trim() && !pendingFiles.length)}>
            发送
          </Button>
        </div>
      </div>
    </div>
  )
}

export function HintLink({ children }: { children: ReactNode }) {
  return (
    <Tooltip title={children}>
      <LinkOutlined />
    </Tooltip>
  )
}

export function CancelButton({ onClick }: { onClick: () => void }) {
  return (
    <Button icon={<CloseOutlined />} onClick={onClick}>
      停止
    </Button>
  )
}
