import React, { useEffect } from 'react'
import { Card, Typography, Space, Spin } from 'antd'
import { RocketOutlined } from '@ant-design/icons'

const { Title, Text } = Typography

/**
 * Playwright AI Platform - SSO Login Page
 * Architecture: sub-platforms delegate auth to Portal (single sign-on)
 * Flow: User -> Playwright:3002 -> redirect to Portal:3003 -> authenticate ->
 *       redirect back to Playwright with token in URL -> App.jsx reads token -> done
 */
function Login({ onLogin }) {
  useEffect(() => {
    const portalUrl = 'http://127.0.0.1:3003'
    const returnUrl = encodeURIComponent(window.location.href.split('?')[0])
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    localStorage.removeItem('menus')
    localStorage.removeItem('permissions')
    window.location.href = portalUrl + '?redirect=' + returnUrl
  }, [])

  return (
    <div style={{
      minHeight: '100vh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      background: 'linear-gradient(135deg, #e6f7ff 0%, #f0f5ff 50%, #f6ffed 100%)',
      padding: 24
    }}>
      <Card style={{
        width: 420, borderRadius: 16,
        boxShadow: '0 8px 32px rgba(0,0,0,0.08)',
        border: 'none'
      }} bodyStyle={{ padding: '40px 36px' }}>
        <div style={{ textAlign: 'center', marginBottom: 32 }}>
          <div style={{
            width: 64, height: 64, borderRadius: '50%',
            background: 'linear-gradient(135deg, #1890ff 0%, #36cfc9 100%)',
            display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
            marginBottom: 16
          }}>
            <RocketOutlined style={{ fontSize: 32, color: '#fff' }} />
          </div>
          <Title level={3} style={{ margin: 0, color: '#1890ff' }}>Playwright AI</Title>
          <Text type='secondary' style={{ fontSize: 14 }}>AI Testing Platform</Text>
        </div>
        <div style={{ textAlign: 'center', marginTop: 24 }}>
          <Space direction='vertical' size='middle' style={{ width: '100%' }}>
            <Spin />
            <Text type='secondary'>Redirecting to Portal for authentication...</Text>
          </Space>
        </div>
      </Card>
    </div>
  )
}

export default Login
