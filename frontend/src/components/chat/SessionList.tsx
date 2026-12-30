import { Button, Dropdown, Input, List, Tooltip, Typography, App as AntApp } from 'antd'
import { DeleteOutlined, EditOutlined, MoreOutlined, PlusOutlined, UnorderedListOutlined } from '@ant-design/icons'
import { useState } from 'react'
import { api } from '../../api/client'
import type { SessionInfo } from '../../api/types'

interface Props {
  sessions: SessionInfo[]
  activeId: number | null
  onSelect: (id: number) => void
  onCreated: (s: SessionInfo) => void
  onChanged: () => void
}

export default function SessionList({ sessions, activeId, onSelect, onCreated, onChanged }: Props) {
  const { message } = AntApp.useApp()
  const [renamingId, setRenamingId] = useState<number | null>(null)
  const [renameText, setRenameText] = useState('')

  const create = async () => {
    try {
      const s = await api<SessionInfo>('/api/sessions', { method: 'POST', body: JSON.stringify({}) })
      onCreated(s)
    } catch (e) {
      message.error((e as Error).message)
    }
  }

  const remove = async (id: number) => {
    try {
      await api(`/api/sessions/${id}`, { method: 'DELETE' })
      onChanged()
    } catch (e) {
      message.error((e as Error).message)
    }
  }

  const commitRename = async (id: number) => {
    if (!renameText.trim()) {
      setRenamingId(null)
      return
    }
    try {
      await api(`/api/sessions/${id}`, { method: 'PATCH', body: JSON.stringify({ title: renameText.trim() }) })
      setRenamingId(null)
      onChanged()
    } catch (e) {
      message.error((e as Error).message)
    }
  }

  return (
    <div className="chat-sidebar">
      <div style={{ padding: 12 }}>
        <Button type="primary" block icon={<PlusOutlined />} onClick={create}>
          新建对话
        </Button>
      </div>
      <div style={{ flex: 1, overflowY: 'auto', padding: '0 8px' }}>
        <List
          dataSource={sessions}
          renderItem={(s) => (
            <List.Item
              key={s.id}
              onClick={() => onSelect(s.id)}
              style={{
                cursor: 'pointer',
                borderRadius: 8,
                padding: '8px 10px',
                background: s.id === activeId ? '#e8f1ff' : undefined,
                border: 'none',
              }}
              actions={
                s.id === activeId
                  ? [
                      <Dropdown
                        key="more"
                        menu={{
                          items: [
                            { key: 'rename', icon: <EditOutlined />, label: '重命名' },
                            { key: 'delete', icon: <DeleteOutlined />, danger: true, label: '删除' },
                          ],
                          onClick: ({ key }) => {
                            if (key === 'rename') {
                              setRenamingId(s.id)
                              setRenameText(s.title)
                            } else if (key === 'delete') {
                              void remove(s.id)
                            }
                          },
                        }}
                      >
                        <Button size="small" type="text" icon={<MoreOutlined />} onClick={(e) => e.stopPropagation()} />
                      </Dropdown>,
                    ]
                  : []
              }
            >
              {renamingId === s.id ? (
                <Input
                  size="small"
                  value={renameText}
                  autoFocus
                  onChange={(e) => setRenameText(e.target.value)}
                  onPressEnter={() => commitRename(s.id)}
                  onBlur={() => commitRename(s.id)}
                  onClick={(e) => e.stopPropagation()}
                />
              ) : (
                <Tooltip title={s.title} placement="right">
                  <Typography.Text ellipsis style={{ display: 'block', maxWidth: 130 }} strong={s.id === activeId}>
                    {s.title || '新对话'}
                  </Typography.Text>
                </Tooltip>
              )}
            </List.Item>
          )}
        />
      </div>
      <div style={{ padding: '8px 12px', borderTop: '1px solid #f0f0f0' }}>
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          <UnorderedListOutlined /> 凭证列表请点击右上角
        </Typography.Text>
      </div>
    </div>
  )
}
