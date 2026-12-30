import { Form, Input, InputNumber, Modal, Select, Space, Tag, Typography } from 'antd'
import { useEffect, useMemo } from 'react'
import type { AccountInfo, Voucher } from '../../api/types'

interface FormValues {
  voucher_date: string
  summary: string
  remark?: string
  lines: { summary: string; account_code: string; debit: string; credit: string }[]
}

export interface VoucherFormModalProps {
  open: boolean
  initial?: Voucher | null
  accounts: AccountInfo[]
  saving: boolean
  onSave: (values: FormValues) => Promise<void>
  onCancel: () => void
}

export default function VoucherFormModal({ open, initial, accounts, saving, onSave, onCancel }: VoucherFormModalProps) {
  const [form] = Form.useForm<FormValues>()
  const leafOptions = useMemo(
    () => accounts.filter((a) => a.is_leaf).map((a) => ({ value: a.code, label: `${a.code} ${a.name}` })),
    [accounts],
  )

  useEffect(() => {
    if (!open) return
    if (initial) {
      form.setFieldsValue({
        voucher_date: initial.voucher_date ?? '',
        summary: initial.summary,
        remark: initial.remark ?? '',
        lines: initial.lines.map((l) => ({
          summary: l.summary,
          account_code: l.account_code,
          debit: Number(l.debit) || null,
          credit: Number(l.credit) || null,
        })),
      } as never)
    } else {
      form.setFieldsValue({
        voucher_date: new Date().toISOString().slice(0, 10),
        summary: '',
        remark: '',
        lines: [
          { summary: '', account_code: '', debit: null, credit: null },
          { summary: '', account_code: '', debit: null, credit: null },
        ],
      } as never)
    }
  }, [open, initial, form])

  // 表单内部行值（InputNumber 存 number | null）
  type InnerLine = { summary?: string; account_code?: string; debit?: number | null; credit?: number | null }
  const watchLines = Form.useWatch('lines', form) as unknown as InnerLine[] | undefined
  const totalDebit = watchLines?.reduce((s, l) => s + (Number(l?.debit) || 0), 0) ?? 0
  const totalCredit = watchLines?.reduce((s, l) => s + (Number(l?.credit) || 0), 0) ?? 0
  const balanced = Math.abs(totalDebit - totalCredit) < 0.005 && totalDebit > 0

  const submit = async () => {
    const raw = await form.validateFields()
    const inner = raw as unknown as {
      voucher_date: string
      summary: string
      remark?: string
      lines: { summary: string; account_code: string; debit?: number | null; credit?: number | null }[]
    }
    await onSave({
      voucher_date: inner.voucher_date,
      summary: inner.summary,
      remark: inner.remark,
      lines: inner.lines.map((l) => ({
        summary: l.summary,
        account_code: l.account_code,
        debit: (l.debit ?? 0).toFixed(2),
        credit: (l.credit ?? 0).toFixed(2),
      })),
    })
  }

  return (
    <Modal
      open={open}
      title={initial ? `修改凭证 ${initial.voucher_no}` : '新增凭证'}
      width={860}
      okText="保存"
      cancelText="取消"
      confirmLoading={saving}
      onOk={() => void submit()}
      onCancel={onCancel}
      okButtonProps={{ disabled: !balanced }}
    >
      <Form form={form} layout="vertical">
        <Space size={12} style={{ display: 'flex' }} align="start">
          <Form.Item name="voucher_date" label="凭证日期" rules={[{ required: true, message: '请输入日期' }]} style={{ width: 200, marginBottom: 0 }}>
            <Input placeholder="YYYY-MM-DD" />
          </Form.Item>
          <Form.Item name="summary" label="摘要" rules={[{ required: true, message: '请输入摘要' }]} style={{ flex: 1, minWidth: 300, marginBottom: 0 }}>
            <Input placeholder="如：报销张三12月差旅住宿费" />
          </Form.Item>
        </Space>
        <Typography.Title level={5}>分录（借贷必须平衡）</Typography.Title>
        <Form.List name="lines">
          {(fields, { add, remove }) => (
            <div className="voucher-form-lines">
              {fields.map(({ key, name }) => (
                <Space key={key} align="baseline" style={{ display: 'flex', flexWrap: 'wrap' }}>
                  <Form.Item name={[name, 'summary']} rules={[{ required: true, message: '摘要' }]}>
                    <Input placeholder="摘要" style={{ width: 180 }} />
                  </Form.Item>
                  <Form.Item name={[name, 'account_code']} rules={[{ required: true, message: '选科目' }]}>
                    <Select showSearch placeholder="会计科目" options={leafOptions} style={{ width: 240 }} optionFilterProp="label" />
                  </Form.Item>
                  <Form.Item name={[name, 'debit']} rules={[{ required: false }]}>
                    <InputNumber placeholder="借方" min={0} precision={2} style={{ width: 110 }} />
                  </Form.Item>
                  <Form.Item name={[name, 'credit']} rules={[{ required: false }]}>
                    <InputNumber placeholder="贷方" min={0} precision={2} style={{ width: 110 }} />
                  </Form.Item>
                  <a onClick={() => remove(name)}>删除</a>
                </Space>
              ))}
              <a onClick={() => add({ summary: '', account_code: '', debit: null, credit: null })}>+ 添加分录行</a>
            </div>
          )}
        </Form.List>
        <div style={{ marginTop: 8 }}>
          <Tag color={balanced ? 'green' : 'red'}>
            借方合计 {totalDebit.toFixed(2)} / 贷方合计 {totalCredit.toFixed(2)}
            {balanced ? '（平衡）' : '（不平）'}
          </Tag>
        </div>
        <Form.Item name="remark" label="备注" style={{ marginTop: 12 }}>
          <Input.TextArea rows={2} placeholder="可空" />
        </Form.Item>
      </Form>
    </Modal>
  )
}
