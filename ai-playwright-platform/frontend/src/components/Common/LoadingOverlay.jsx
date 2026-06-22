import React from 'react'
import { useTranslation } from 'react-i18next'
import { Spin, Typography } from 'antd'

const { Text } = Typography

export function LoadingOverlay({ tip, visible }) {
  const { t } = useTranslation()
  const displayTip = tip || t('common.loading')

  if (!visible) return null

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      background: 'rgba(255, 255, 255, 0.8)',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 9999,
      backdropFilter: 'blur(2px)'
    }}>
      <Spin size="large" />
      <Text style={{ marginTop: 16, color: '#8c8c8c' }}>{displayTip}</Text>
    </div>
  )
}
