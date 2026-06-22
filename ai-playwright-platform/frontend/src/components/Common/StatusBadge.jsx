import React from 'react'
import { useTranslation } from 'react-i18next'
import { Tag, Spin } from 'antd'
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  LoadingOutlined,
  ClockCircleOutlined,
  RocketOutlined,
  FileTextOutlined,
  ExperimentOutlined,
  StopOutlined
} from '@ant-design/icons'

export function StatusBadge({ status, showIcon = true }) {
  const { t } = useTranslation()
  const statusConfig = {
    pending: { color: 'default', text: t('playwright.dashboard.statusPending'), icon: <ClockCircleOutlined /> },
    validating: { color: 'processing', text: t('playwright.dashboard.statusValidating'), icon: <LoadingOutlined spin /> },
    running: { color: 'processing', text: t('playwright.dashboard.statusRunning'), icon: <RocketOutlined /> },
    analyzing: { color: 'warning', text: t('playwright.dashboard.statusAnalyzing'), icon: <ExperimentOutlined /> },
    reporting: { color: 'warning', text: t('playwright.dashboard.statusReporting'), icon: <FileTextOutlined /> },
    completed: { color: 'success', text: t('playwright.dashboard.statusCompleted'), icon: <CheckCircleOutlined /> },
    failed: { color: 'error', text: t('playwright.dashboard.statusFailed'), icon: <CloseCircleOutlined /> },
    stopped: { color: 'warning', text: t('playwright.dashboard.statusStopped'), icon: <StopOutlined /> }
  }
  const config = statusConfig[status] || statusConfig.pending

  return (
    <Tag 
      icon={showIcon ? config.icon : null} 
      color={config.color}
      style={{ fontSize: 13, padding: '2px 8px' }}
    >
      {config.text}
    </Tag>
  )
}

export function StatusIcon({ status }) {
  const { t } = useTranslation()
  const statusConfig = {
    pending: { color: 'default', text: t('playwright.dashboard.statusPending'), icon: <ClockCircleOutlined /> },
    validating: { color: 'processing', text: t('playwright.dashboard.statusValidating'), icon: <LoadingOutlined spin /> },
    running: { color: 'processing', text: t('playwright.dashboard.statusRunning'), icon: <RocketOutlined /> },
    analyzing: { color: 'warning', text: t('playwright.dashboard.statusAnalyzing'), icon: <ExperimentOutlined /> },
    reporting: { color: 'warning', text: t('playwright.dashboard.statusReporting'), icon: <FileTextOutlined /> },
    completed: { color: 'success', text: t('playwright.dashboard.statusCompleted'), icon: <CheckCircleOutlined /> },
    failed: { color: 'error', text: t('playwright.dashboard.statusFailed'), icon: <CloseCircleOutlined /> },
    stopped: { color: 'warning', text: t('playwright.dashboard.statusStopped'), icon: <StopOutlined /> }
  }
  const config = statusConfig[status] || statusConfig.pending
  return config.icon
}

export function StatusText({ status }) {
  const { t } = useTranslation()
  const statusConfig = {
    pending: { color: 'default', text: t('playwright.dashboard.statusPending'), icon: <ClockCircleOutlined /> },
    validating: { color: 'processing', text: t('playwright.dashboard.statusValidating'), icon: <LoadingOutlined spin /> },
    running: { color: 'processing', text: t('playwright.dashboard.statusRunning'), icon: <RocketOutlined /> },
    analyzing: { color: 'warning', text: t('playwright.dashboard.statusAnalyzing'), icon: <ExperimentOutlined /> },
    reporting: { color: 'warning', text: t('playwright.dashboard.statusReporting'), icon: <FileTextOutlined /> },
    completed: { color: 'success', text: t('playwright.dashboard.statusCompleted'), icon: <CheckCircleOutlined /> },
    failed: { color: 'error', text: t('playwright.dashboard.statusFailed'), icon: <CloseCircleOutlined /> },
    stopped: { color: 'warning', text: t('playwright.dashboard.statusStopped'), icon: <StopOutlined /> }
  }
  const config = statusConfig[status] || statusConfig.pending
  return <span style={{ color: config.color === 'error' ? '#f5222d' : config.color === 'success' ? '#52c41a' : '#1890ff' }}>{config.text}</span>
}
