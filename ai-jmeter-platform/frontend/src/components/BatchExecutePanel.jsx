import React, { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { Tag, Progress, Button, Space, Typography, message } from 'antd'
import { StopOutlined, CheckCircleOutlined, CloseCircleOutlined, SyncOutlined } from '@ant-design/icons'
import { executeApi } from '../services/api'

const { Text } = Typography

const STATUS_CONFIG = {
  running: { color: 'processing', icon: <SyncOutlined spin /> },
  completed: { color: 'success', icon: <CheckCircleOutlined /> },
  stopped: { color: 'default', icon: <StopOutlined /> },
  failed: { color: 'error', icon: <CloseCircleOutlined /> },
}

export default function BatchExecutePanel({ batchId, onStop }) {
  const { t } = useTranslation()
  const [status, setStatus] = React.useState(null) // { total, current, status, results }
  const [stopping, setStopping] = React.useState(false)
  const [loading, setLoading] = React.useState(false)
  const timerRef = useRef(null)

  useEffect(() => {
    if (!batchId) return
    setLoading(true)
    const poll = async () => {
      try {
        const r = await executeApi.batchResult(batchId)
        if (r.success) {
          setStatus(r)
          if (r.status === 'running') {
            timerRef.current = setTimeout(poll, 3000)
          } else {
            setLoading(false)
            if (onStop) onStop()
          }
        }
      } catch {
        setLoading(false)
        if (onStop) onStop()
      }
    }
    poll()
    return () => { if (timerRef.current) clearTimeout(timerRef.current) }
  }, [batchId])

  const handleStop = async () => {
    setStopping(true)
    try {
      const r = await executeApi.batchStop(batchId)
      if (r?.success) {
        message.success(t('batchExecute.stoppedMsg'))
        if (timerRef.current) clearTimeout(timerRef.current)
        setLoading(false)
        if (onStop) onStop()
      } else {
        message.error(r?.error || t('batchExecute.stopFailed'))
      }
    } catch {
      message.error(t('batchExecute.stopFailed'))
    } finally {
      setStopping(false)
    }
  }

  if (!batchId) return null
  if (!status) return (
    <div style={{
      border: '1px solid #d9d9d9',
      borderRadius: 8,
      padding: '12px 16px',
      marginBottom: 12,
      background: '#fafafa',
      textAlign: 'center',
    }}>
      <Text type="secondary">{t('batchExecute.connecting')}</Text>
    </div>
  )

  const cfg = STATUS_CONFIG[status.status] || STATUS_CONFIG.running
  const pct = status.total > 0 ? Math.round((status.current || 0) / status.total * 100) : 0
  const completedCount = (status.results || []).filter(r => r.status === 'completed').length
  const failedCount = (status.results || []).filter(r => r.status === 'failed').length

  return (
    <div style={{
      border: '1px solid #d9d9d9',
      borderRadius: 8,
      padding: '12px 16px',
      marginBottom: 12,
      background: '#fafafa',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <Space>
          <Tag icon={cfg.icon} color={cfg.color}>{t('batchExecute.' + (status.status === 'running' ? 'inProgress' : status.status === 'completed' ? 'completed' : status.status === 'stopped' ? 'stopped' : 'failed'))}</Tag>
          <Text strong style={{ fontSize: 14 }}>
            {status.current || 0} / {status.total || 0}
          </Text>
          {failedCount > 0 && <Tag color="error">{t('batchExecute.failedCount', { count: failedCount })}</Tag>}
          {completedCount > 0 && <Tag color="success">{t('batchExecute.successCount', { count: completedCount })}</Tag>}
        </Space>
        {status.status === 'running' && (
          <Button size="small" danger icon={<StopOutlined />} loading={stopping} onClick={handleStop}>
            {t('batchExecute.stop')}
          </Button>
        )}
        {status.status !== 'running' && (
          <Text type="secondary" style={{ fontSize: 13 }}>
            {status.status === 'completed' ? t('batchExecute.allCompleted') : status.status === 'stopped' ? t('batchExecute.manuallyStopped') : t('batchExecute.executionEnded')}
          </Text>
        )}
      </div>

      <Progress
        percent={pct}
        status={status.status === 'failed' ? 'exception' : status.status === 'completed' ? 'success' : 'active'}
        size="small"
        showInfo={false}
        strokeColor={status.status === 'failed' ? '#ff4d4f' : '#1890ff'}
      />

      {(status.results || []).length > 0 && (
        <div style={{ marginTop: 8 }}>
          {(status.results || []).map((r, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#666', lineHeight: '20px' }}>
              {r.status === 'completed'
                ? <CheckCircleOutlined style={{ color: '#52c41a', fontSize: 11 }} />
                : r.status === 'failed'
                ? <CloseCircleOutlined style={{ color: '#ff4d4f', fontSize: 11 }} />
                : <SyncOutlined spin style={{ fontSize: 11 }} />}
              <span style={{ color: '#333' }}>{r.name || r.script_id || t('batchExecute.scriptN', { n: i + 1 })}</span>
              {r.error && <Text type="danger" style={{ fontSize: 11 }}> — {r.error}</Text>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
