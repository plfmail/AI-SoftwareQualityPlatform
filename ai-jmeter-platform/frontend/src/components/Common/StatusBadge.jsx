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
  StopOutlined,
  ExclamationCircleOutlined
} from '@ant-design/icons'

const statusConfig = {
  pending: { color: 'default', icon: <ClockCircleOutlined /> },
  validating: { color: 'processing', icon: <LoadingOutlined spin /> },
  running: { color: 'processing', icon: <RocketOutlined /> },
  analyzing: { color: 'warning', icon: <ExperimentOutlined /> },
  reporting: { color: 'warning', icon: <FileTextOutlined /> },
  completed: { color: 'success', icon: <CheckCircleOutlined /> },
  failed: { color: 'error', icon: <CloseCircleOutlined /> },
  stopped: { color: 'warning', icon: <StopOutlined /> },
  stalled: { color: 'warning', icon: <ExclamationCircleOutlined /> }
}

export function StatusBadge({ status, showIcon = true }) {
  const { t } = useTranslation()
  const config = statusConfig[status] || statusConfig.pending
  const textMap = {
    pending: t('statusBadge.pending'),
    validating: t('statusBadge.validating'),
    running: t('statusBadge.running'),
    analyzing: t('statusBadge.analyzing'),
    reporting: t('statusBadge.reporting'),
    completed: t('statusBadge.completed'),
    failed: t('statusBadge.failed'),
    stopped: t('statusBadge.stopped'),
    stalled: t('statusBadge.stalled'),
  }

  return (
    <Tag 
      icon={showIcon ? config.icon : null} 
      color={config.color}
      style={{ fontSize: 13, padding: '2px 8px' }}
    >
      {textMap[status] || textMap.pending}
    </Tag>
  )
}

export function StatusIcon({ status }) {
  const config = statusConfig[status] || statusConfig.pending
  return config.icon
}

export function StatusText({ status }) {
  const { t } = useTranslation()
  const config = statusConfig[status] || statusConfig.pending
  const textMap = {
    pending: t('statusBadge.pending'),
    validating: t('statusBadge.validating'),
    running: t('statusBadge.running'),
    analyzing: t('statusBadge.analyzing'),
    reporting: t('statusBadge.reporting'),
    completed: t('statusBadge.completed'),
    failed: t('statusBadge.failed'),
    stopped: t('statusBadge.stopped'),
    stalled: t('statusBadge.stalled'),
  }
  return <span style={{ color: config.color === 'error' ? '#f5222d' : config.color === 'success' ? '#52c41a' : '#1890ff' }}>{textMap[status] || textMap.pending}</span>
}
