import { App as AntApp, Button, Card, Form, Input, Typography } from 'antd'
import { Navigate, useNavigate } from 'react-router-dom'
import { login } from '../api/client'
import { useAuth } from '../auth/AuthContext'

interface FormValues {
  username: string
  password: string
}

export default function Login() {
  const { user, setUser } = useAuth()
  const nav = useNavigate()
  const { message } = AntApp.useApp()
  const [form] = Form.useForm<FormValues>()

  if (user) return <Navigate to="/" replace />

  const onSubmit = async (values: FormValues) => {
    try {
      const u = await login(values.username.trim(), values.password)
      setUser(u)
      message.success(`欢迎，${u.full_name || u.username}`)
      nav('/')
    } catch (e) {
      message.error((e as Error).message || '登录失败')
    }
  }

  return (
    <div className="login-page">
      <Card className="login-card" variant="outlined">
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <Typography.Title level={3} style={{ margin: 0 }}>
            VoucherSmith
          </Typography.Title>
          <Typography.Text type="secondary">对话式凭证智能助手</Typography.Text>
        </div>
        <Form form={form} layout="vertical" initialValues={{ username: '', password: '' }} onFinish={onSubmit}>
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input placeholder="demo 或 premium" autoFocus />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password placeholder="密码" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block>
            登录
          </Button>
        </Form>
        <Typography.Paragraph type="secondary" style={{ marginTop: 16, marginBottom: 0, fontSize: 12 }}>
          演示账号：demo / demo123（普通用户），premium / premium123（高级用户，可导入业务规则）
        </Typography.Paragraph>
      </Card>
    </div>
  )
}
