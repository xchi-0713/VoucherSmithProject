import { Button, Space, Tag, Typography } from 'antd'
import { Link } from 'react-router-dom'
import type { Voucher } from '../../api/types'

interface Props {
  voucher: Voucher
  /** 在历史消息里紧凑展示 */
  compact?: boolean
}

export default function VoucherCard({ voucher, compact }: Props) {
  const isVoid = voucher.status === 'void'
  return (
    <div className={`voucher-card${isVoid ? ' void' : ''}`}>
      <div className="voucher-card-head">
        <Space size={8}>
          <Typography.Text strong>{voucher.voucher_no}</Typography.Text>
          <Tag color={isVoid ? 'red' : voucher.source === 'agent' ? 'blue' : 'green'}>
            {isVoid ? '已作废' : voucher.source === 'agent' ? '智能体生成' : '手工录入'}
          </Tag>
          {voucher.rule_codes?.map((c) => (
            <Tag key={c} color="purple">
              {c}
            </Tag>
          ))}
        </Space>
        <Link to={`/vouchers/${voucher.id}`}>
          <Button size="small" type="link">
            查看凭证 →
          </Button>
        </Link>
      </div>
      <Typography.Text type="secondary" style={{ fontSize: 13 }}>
        {voucher.voucher_date}　{voucher.summary}
      </Typography.Text>
      <table className="voucher-lines">
        <thead>
          <tr>
            <th style={{ width: compact ? 90 : 160 }}>摘要</th>
            <th>会计科目</th>
            <th style={{ width: 110, textAlign: 'right' }}>借方</th>
            <th style={{ width: 110, textAlign: 'right' }}>贷方</th>
          </tr>
        </thead>
        <tbody>
          {voucher.lines.map((l, i) => (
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
              <strong>{voucher.total}</strong>
            </td>
            <td className="num">
              <strong>{voucher.total}</strong>
            </td>
          </tr>
        </tbody>
      </table>
      {isVoid && voucher.void_reason && (
        <Typography.Text type="danger" style={{ fontSize: 12 }}>
          作废原因：{voucher.void_reason}
        </Typography.Text>
      )}
    </div>
  )
}
