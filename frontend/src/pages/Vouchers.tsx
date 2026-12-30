import {
  App as AntApp,
  Button,
  DatePicker,
  Input,
  Popconfirm,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd'
import { ArrowLeftOutlined, EditOutlined, FileTextOutlined, PlusOutlined } from '@ant-design/icons'
import type { Dayjs } from 'dayjs'
import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import type { AccountInfo, Voucher, VoucherPage } from '../api/types'
import VoucherFormModal from '../components/voucher/VoucherFormModal'

export default function Vouchers() {
  const { message } = AntApp.useApp()
  const nav = useNavigate()
  const { id } = useParams()
  const [searchParams] = useSearchParams()
  const highlightId = id ? Number(id) : null

  const [data, setData] = useState<Voucher[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [accounts, setAccounts] = useState<AccountInfo[]>([])
  const [query, setQuery] = useState({
    page: 1,
    size: 20,
    keyword: searchParams.get('keyword') ?? '',
    status: searchParams.get('status') ?? '',
    date: null as [Dayjs | null, Dayjs | null] | null,
  })
  const [editing, setEditing] = useState<Voucher | null>(null)
  const [creating, setCreating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [expanded, setExpanded] = useState<number[]>(highlightId ? [highlightId] : [])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      params.set('page', String(query.page))
      params.set('size', String(query.size))
      if (query.keyword) params.set('keyword', query.keyword)
      if (query.status) params.set('status', query.status)
      if (query.date?.[0]) params.set('date_from', query.date[0].format('YYYY-MM-DD'))
      if (query.date?.[1]) params.set('date_to', query.date[1].format('YYYY-MM-DD'))
      const page = await api<VoucherPage>(`/api/vouchers?${params}`)
      setData(page.items)
      setTotal(page.total)
      if (highlightId) setExpanded([highlightId])
    } catch (e) {
      message.error((e as Error).message)
    } finally {
      setLoading(false)
    }
  }, [query, highlightId, message])

  useEffect(() => {
    void load()
    void api<AccountInfo[]>('/api/accounts').then(setAccounts).catch(() => {})
  }, [load])

  const saveVoucher = async (values: {
    voucher_date: string
    summary: string
    remark?: string
    lines: { summary: string; account_code: string; debit: string; credit: string }[]
  }) => {
    setSaving(true)
    try {
      if (editing) {
        await api(`/api/vouchers/${editing.id}`, { method: 'PUT', body: JSON.stringify(values) })
        message.success(`凭证 ${editing.voucher_no} 已修改`)
      } else {
        await api('/api/vouchers', { method: 'POST', body: JSON.stringify(values) })
        message.success('凭证已创建')
      }
      setEditing(null)
      setCreating(false)
      await load()
    } catch (e) {
      message.error((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  const voidVoucher = async (v: Voucher) => {
    try {
      await api(`/api/vouchers/${v.id}/void`, { method: 'POST', body: JSON.stringify({ reason: '用户从列表页作废' }) })
      message.success(`凭证 ${v.voucher_no} 已作废`)
      await load()
    } catch (e) {
      message.error((e as Error).message)
    }
  }

  return (
    <div className="vouchers-page">
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Space size={12}>
          <Button icon={<ArrowLeftOutlined />} onClick={() => nav('/')}>
            返回对话
          </Button>
          <Typography.Title level={4} style={{ margin: 0 }}>
            凭证列表
          </Typography.Title>
        </Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreating(true)}>
          新增凭证
        </Button>
      </div>

      <Space size={8} style={{ marginBottom: 12, display: 'flex', flexWrap: 'wrap' }}>
        <Input.Search
          placeholder="凭证号 / 摘要"
          defaultValue={query.keyword}
          style={{ width: 220 }}
          allowClear
          onSearch={(v) => setQuery((q) => ({ ...q, keyword: v, page: 1 }))}
        />
        <Select
          placeholder="状态"
          allowClear
          style={{ width: 130 }}
          value={query.status || undefined}
          options={[
            { value: 'active', label: '有效' },
            { value: 'void', label: '已作废' },
          ]}
          onChange={(v) => setQuery((q) => ({ ...q, status: v ?? '', page: 1 }))}
        />
        <DatePicker.RangePicker
          onChange={(dates) => setQuery((q) => ({ ...q, date: dates as [Dayjs | null, Dayjs | null] | null, page: 1 }))}
        />
      </Space>

      <Table<Voucher>
        rowKey="id"
        loading={loading}
        dataSource={data}
        size="middle"
        rowClassName={(r) => (r.id === highlightId ? 'ant-table-row-highlight' : '')}
        pagination={{
          current: query.page,
          pageSize: query.size,
          total,
          showTotal: (t) => `共 ${t} 张`,
          onChange: (p, s) => setQuery((q) => ({ ...q, page: p, size: s })),
        }}
        expandable={{
          expandedRowKeys: expanded,
          onExpand: (open, record) => setExpanded(open ? [record.id] : []),
          expandedRowRender: (record) => (
            <div className="voucher-card" style={{ margin: 0 }}>
              <table className="voucher-lines">
                <thead>
                  <tr>
                    <th>摘要</th>
                    <th>会计科目</th>
                    <th style={{ textAlign: 'right' }}>借方</th>
                    <th style={{ textAlign: 'right' }}>贷方</th>
                  </tr>
                </thead>
                <tbody>
                  {record.lines.map((l, i) => (
                    <tr key={i}>
                      <td>{l.summary}</td>
                      <td>
                        {l.account_code} {l.account_name ?? ''}
                      </td>
                      <td className="num">{Number(l.debit) ? l.debit : ''}</td>
                      <td className="num">{Number(l.credit) ? l.credit : ''}</td>
                    </tr>
                  ))}
                  <tr>
                    <td colSpan={2}>
                      <strong>合计</strong>
                    </td>
                    <td className="num">
                      <strong>{record.total}</strong>
                    </td>
                    <td className="num">
                      <strong>{record.total}</strong>
                    </td>
                  </tr>
                </tbody>
              </table>
              {record.rule_codes.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  依据规则：{record.rule_codes.map((c) => <Tag key={c} color="purple">{c}</Tag>)}
                </div>
              )}
              {record.remark && <div style={{ marginTop: 6, color: 'rgba(0,0,0,0.65)' }}>备注：{record.remark}</div>}
            </div>
          ),
        }}
        columns={[
          {
            title: '凭证号',
            dataIndex: 'voucher_no',
            width: 140,
            render: (no: string) => (
              <Space>
                <FileTextOutlined />
                {no}
              </Space>
            ),
          },
          { title: '日期', dataIndex: 'voucher_date', width: 110 },
          { title: '摘要', dataIndex: 'summary', ellipsis: true },
          {
            title: '金额',
            dataIndex: 'total',
            width: 120,
            align: 'right' as const,
            render: (t: string) => `¥${t}`,
          },
          {
            title: '来源',
            dataIndex: 'source',
            width: 100,
            render: (s: string) => (
              <Tag color={s === 'agent' ? 'blue' : 'green'}>{s === 'agent' ? '智能体' : '手工'}</Tag>
            ),
          },
          {
            title: '状态',
            dataIndex: 'status',
            width: 90,
            render: (s: string) =>
              s === 'active' ? <Tag color="green">有效</Tag> : <Tag color="red">已作废</Tag>,
          },
          {
            title: '操作',
            key: 'op',
            width: 150,
            render: (_, record) => (
              <Space size={4}>
                <Button
                  size="small"
                  icon={<EditOutlined />}
                  disabled={record.status === 'void'}
                  onClick={() => setEditing(record)}
                >
                  修改
                </Button>
                <Popconfirm title={`作废凭证 ${record.voucher_no}？`} onConfirm={() => void voidVoucher(record)}>
                  <Button size="small" danger disabled={record.status === 'void'}>
                    作废
                  </Button>
                </Popconfirm>
              </Space>
            ),
          },
        ]}
      />

      <VoucherFormModal
        open={creating || editing !== null}
        initial={editing}
        accounts={accounts}
        saving={saving}
        onSave={saveVoucher}
        onCancel={() => {
          setCreating(false)
          setEditing(null)
        }}
      />
    </div>
  )
}
