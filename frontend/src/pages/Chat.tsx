import { App as AntApp, Button, Space, Tag, Typography } from 'antd'
import { OrderedListOutlined, LogoutOutlined, UserOutlined } from '@ant-design/icons'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, streamChat } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import type { FileInfo, MessageInfo, SessionInfo } from '../api/types'
import SessionList from '../components/chat/SessionList'
import MessageList from '../components/chat/MessageList'
import ChatInput from '../components/chat/ChatInput'
import ConfirmDialog from '../components/chat/ConfirmDialog'
import { initialStream, reduceEvent, type StreamState } from '../components/chat/model'
import type { ToolCallPayload } from '../api/types'

export default function Chat() {
  const { user, logout } = useAuth()
  const nav = useNavigate()
  const { message } = AntApp.useApp()

  const [sessions, setSessions] = useState<SessionInfo[]>([])
  const [activeId, setActiveId] = useState<number | null>(null)
  const [messages, setMessages] = useState<MessageInfo[]>([])
  const [pendingFiles, setPendingFiles] = useState<FileInfo[]>([])
  const [streaming, setStreaming] = useState<StreamState | null>(null)
  const [confirmCalls, setConfirmCalls] = useState<ToolCallPayload[] | null>(null)
  const [confirmLoading, setConfirmLoading] = useState(false)
  const bodyRef = useRef<HTMLDivElement>(null)

  const loadSessions = useCallback(async () => {
    const list = await api<SessionInfo[]>('/api/sessions')
    setSessions(list)
    return list
  }, [])

  const loadMessages = useCallback(async (sid: number) => {
    setMessages(await api<MessageInfo[]>(`/api/sessions/${sid}/messages`))
  }, [])

  useEffect(() => {
    void (async () => {
      const list = await loadSessions()
      if (list.length) {
        setActiveId(list[0].id)
        await loadMessages(list[0].id)
      }
    })()
  }, [loadSessions, loadMessages])

  // 自动滚动到底部
  useEffect(() => {
    bodyRef.current?.scrollTo({ top: bodyRef.current.scrollHeight })
  }, [messages, streaming])

  const consume = useCallback(() => {
    return (ev: Parameters<typeof reduceEvent>[1]) => {
      setStreaming((prev) => {
        if (!prev) return prev
        return reduceEvent(prev, ev)
      })
      if (ev.type === 'REQUIRE_USER_CONFIRM') {
        setConfirmCalls(ev.tool_calls)
      }
    }
  }, [])

  const finishTurn = useCallback(
    async (sid: number, hadError: boolean) => {
      await loadSessions()
      await loadMessages(sid)
      setStreaming(null)
      if (hadError) void api('/api/health') // 触发一次健康检查无妨
    },
    [loadSessions, loadMessages],
  )

  const send = useCallback(
    async (text: string) => {
      if (!activeId) return
      const sid = activeId
      const fileIds = pendingFiles.map((f) => f.id)
      setPendingFiles([])
      setStreaming({ ...initialStream })
      try {
        await streamChat(
          `/api/chat/sessions/${sid}/messages`,
          { content: text, file_ids: fileIds },
          consume(),
        )
      } catch (e) {
        message.error((e as Error).message)
      }
      await finishTurn(sid, false)
    },
    [activeId, pendingFiles, consume, finishTurn, message],
  )

  const replyConfirm = useCallback(
    async (confirmed: boolean) => {
      if (!activeId || !streaming) return
      const sid = activeId
      setConfirmLoading(true)
      try {
        await streamChat(
          `/api/chat/sessions/${sid}/confirm`,
          {
            reply_id: streaming.replyId ?? '',
            confirmed,
            tool_call_ids: (confirmCalls ?? []).map((t) => t.id),
          },
          consume(),
        )
      } catch (e) {
        message.error((e as Error).message)
      } finally {
        setConfirmLoading(false)
        setConfirmCalls(null)
        await finishTurn(sid, false)
      }
    },
    [activeId, streaming, confirmCalls, consume, finishTurn, message],
  )

  const selectSession = async (sid: number) => {
    setActiveId(sid)
    setStreaming(null)
    setConfirmCalls(null)
    await loadMessages(sid)
    const s = sessions.find((x) => x.id === sid)
    if (s?.pending_confirm) {
      // 有未完成的确认：展示提示，让用户发送 confirm 或忽略
      message.warning('该会话有未确认的操作，可在输入框直接发送新消息继续')
    }
  }

  const removeSession = async () => {
    await loadSessions()
    if (activeId && !sessions.some((s) => s.id === activeId)) {
      setActiveId(sessions[0]?.id ?? null)
      setMessages([])
    }
  }

  return (
    <div className="page-full">
      <div className="chat-header">
        <Space size={12}>
          <Typography.Title level={4} style={{ margin: 0 }}>
            VoucherSmith
          </Typography.Title>
          <Tag color="blue">对话式凭证智能体</Tag>
        </Space>
        <Space size={8}>
          <Link to="/vouchers">
            <Button icon={<OrderedListOutlined />}>凭证列表</Button>
          </Link>
          <Tag icon={<UserOutlined />}>
            {user?.full_name || user?.username}
            {user?.role === 'premium' ? '（高级）' : ''}
          </Tag>
          <Button
            icon={<LogoutOutlined />}
            onClick={() => {
              logout()
              nav('/login')
            }}
          >
            退出
          </Button>
        </Space>
      </div>
      <div className="chat-layout">
        <SessionList
          sessions={sessions}
          activeId={activeId}
          onSelect={(id) => void selectSession(id)}
          onCreated={(s) => {
            setSessions((prev) => [s, ...prev])
            setActiveId(s.id)
            setMessages([])
          }}
          onChanged={removeSession}
        />
        <div className="chat-main">
          <div className="chat-body" ref={bodyRef}>
            <MessageList messages={messages} pendingFiles={pendingFiles} streaming={streaming} />
          </div>
          <ChatInput
            disabled={streaming !== null}
            pendingFiles={pendingFiles}
            onFilesChange={setPendingFiles}
            onSend={(t) => void send(t)}
            sessionId={activeId}
          />
        </div>
      </div>
      <ConfirmDialog
        open={confirmCalls !== null && streaming !== null}
        toolCalls={confirmCalls ?? []}
        loading={confirmLoading}
        onConfirm={() => void replyConfirm(true)}
        onCancel={() => void replyConfirm(false)}
      />
    </div>
  )
}
