import React, { useState, useEffect, useCallback, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Table, Tag, Button, Space, Typography, Spin, Empty, message,
  Popconfirm, Badge, Modal, Form, Input, Divider
} from 'antd'
import {
  ReloadOutlined, StopOutlined, PlayCircleOutlined,
  CheckCircleOutlined, CloseCircleOutlined, SyncOutlined,
  PlusOutlined, DeleteOutlined
} from '@ant-design/icons'
import { playwrightApi } from '../services/api'

const { Text } = Typography

export default function PlaywrightBatchPanel() {
  const { t } = useTranslation()
  const STATUS_CONFIG = {
    running: { color: 'processing', icon: <SyncOutlined spin />, text: t('playwright.batchpanel.statusRunning') },
    completed: { color: 'success', icon: <CheckCircleOutlined />, text: t('playwright.batchpanel.statusCompleted') },
    stopped: { color: 'default', icon: <StopOutlined />, text: t('playwright.batchpanel.statusStopped') },
    failed: { color: 'error', icon: <CloseCircleOutlined />, text: t('playwright.batchpanel.statusFailed') },
  }
  const [batches, setBatches] = useState([])
  const [loading, setLoading] = useState(false)
  const [stopping, setStopping] = useState({})
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [form] = Form.useForm()
  const timerRef = useRef(null)

  const fetchBatches = useCallback(async () => {
    try {
      const res = await playwrightApi.batchList().catch(() => ({ items: [] }))
      setBatches(res?.items || [])
      const hasRunning = (res?.items || []).some(b => b.status === 'running')
      if (hasRunning && !timerRef.current) {
        timerRef.current = setTimeout(() => fetchBatches(), 3000)
      } else if (!hasRunning && timerRef.current) {
        clearTimeout(timerRef.current)
        timerRef.current = null
      }
    } catch (e) {
      console.error('fetchBatches error', e)
    }
  }, [])

  useEffect(() => {
    setLoading(true)
    fetchBatches().finally(() => setLoading(false))
    const iv = setInterval(fetchBatches, 15000)
    return () => {
      clearInterval(iv)
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [fetchBatches])

  const handleStop = async (batchId) => {
    setStopping(prev => ({ ...prev, [batchId]: true }))
    try {
      const res = await playwrightApi.batchStop(batchId)
      if (res?.success) {
        message.success(t('playwright.batchpanel.stopped'))
        fetchBatches()
      } else {
        message.error(res?.error || t('playwright.batchpanel.stopFailed'))
      }
    } catch (e) {
      message.error(t('playwright.batchpanel.stopFailed'))
    } finally {
      setStopping(prev => ({ ...prev, [batchId]: false }))
    }
  }

  const handleCreateBatch = async () => {
    try {
      const vals = await form.validateFields()
      const lines = vals.requirements.split('\n').filter(l => l.trim().length > 0)
      const requirements = lines.map(line => {
        const parts = line.split('|')
        const name = parts[0]?.trim() || `script_${Date.now()}`
        const requirement = parts.length > 1 ? parts[1]?.trim() : parts[0]?.trim()
        return { name, requirement }
      })
      if (!requirements.length) {
        message.warning(t('playwright.batchpanel.pleaseEnterOne'))
        return
      }
      setSubmitting(true)
      const res = await playwrightApi.batchGenerate({
        name: vals.name || `${t('playwright.testlab.playwrightBatchGen')}_${Date.now()}`,
        requirements
      })
      if (res?.success) {
        message.success(t('playwright.batchpanel.submitSuccess', { total: res.total }))
        setCreateModalOpen(false)
        form.resetFields()
        fetchBatches()
      } else {
        message.error(res?.error || t('playwright.batchpanel.submitFailed'))
      }
    } catch (e) {
      message.error(e.message || t('playwright.batchpanel.submitFailed'))
    } finally {
      setSubmitting(false)
    }
  }

  const columns = [
    {
      title: t('playwright.batchpanel.taskName'),
      dataIndex: 'name',
      key: 'name',
      render: (v, r) => (
        <Space direction="vertical" size={0}>
          <Text strong style={{ fontSize: 14 }}>{v || t('playwright.batchpanel.noName')}</Text>
          <Text type="secondary" style={{ fontSize: 12 }}>{(r.id || r.batch_id)}</Text>
        </Space>
      )
    },
    {
      title: t('playwright.batchpanel.status'),
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (v) => {
        const cfg = STATUS_CONFIG[v] || STATUS_CONFIG.stopped
        return <Tag icon={cfg.icon} color={cfg.color}>{cfg.text}</Tag>
      }
    },
    {
      title: t('playwright.batchpanel.progress'),
      key: 'progress',
      width: 140,
      render: (_, r) => (
        <Space direction="vertical" size={0} style={{ width: '100%' }}>
          <Text style={{ fontSize: 13 }}>{r.current || 0} / {r.total || 0}</Text>
          <div style={{ background: '#f0f0f0', borderRadius: 4, height: 4, width: '100%' }}>
            <div style={{
              background: r.status === 'running' ? '#1890ff'
                : r.status === 'completed' ? '#52c41a' : '#d9d9d9',
              borderRadius: 4, height: 4,
              width: `${r.total > 0 ? Math.round((r.current || 0) / r.total * 100) : 0}%`
            }} />
          </div>
          <Text type="secondary" style={{ fontSize: 11 }}>
            {r.success_count > 0 || r.failed_count > 0
              ? `${t('playwright.dashboard.statusCompleted')}${r.success_count || 0}  ${t('playwright.dashboard.statusFailed')}${r.failed_count || 0}`
              : ''}
          </Text>
        </Space>
      )
    },
    {
      title: t('playwright.batchpanel.createTime'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 160,
      render: v => v ? new Date(v).toLocaleString('zh-CN', { hour12: false }) : '-'
    },
    {
      title: t('playwright.batchpanel.action'),
      key: 'action',
      width: 90,
      render: (_, r) => (
        r.status === 'running' ? (
          <Popconfirm
            title={t("playwright.batchpanel.confirmStop")}
            onConfirm={() => handleStop(r.id || r.batch_id)}
            okText={t("playwright.batchpanel.confirm")}
            cancelText={t("playwright.batchpanel.cancel")}
          >
            <Button size="small" danger icon={<StopOutlined />} loading={stopping[r.id || r.batch_id]}>
              {t('playwright.batchpanel.stop')}
            </Button>
          </Popconfirm>
        ) : (
          <Button size="small" disabled icon={<StopOutlined />}>{t('playwright.batchpanel.stop')}</Button>
        )
      )
    }
  ]

  return (
    <div style={{ padding: '0 4px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <Space>
          <Text type="secondary" style={{ fontSize: 13 }}>
            {t('playwright.batchpanel.totalRecords', { count: batches.length })}
          </Text>
          <Button size="small" icon={<ReloadOutlined />} onClick={fetchBatches} loading={loading}>
            {t('playwright.batchpanel.refresh')}
          </Button>
        </Space>
        <Button type="primary" size="small" icon={<PlusOutlined />} onClick={() => setCreateModalOpen(true)}>
          {t('playwright.batchpanel.newBatchGenerate')}
        </Button>
      </div>

      <Table
        dataSource={batches}
        columns={columns}
        rowKey={(r) => r.id || r.batch_id}
        size="small"
        pagination={{ pageSize: 10, size: 'small' }}
        locale={{ emptyText: <Empty description={t("playwright.batchpanel.noBatchRecords")} /> }}
        loading={loading && batches.length === 0}
      />

      <Modal
        title={t('playwright.batchpanel.createBatchTitle')}
        open={createModalOpen}
        onCancel={() => { setCreateModalOpen(false); form.resetFields() }}
        onOk={handleCreateBatch}
        okText={t("playwright.batchpanel.submitBatch")}
        confirmLoading={submitting}
        width={600}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label={t("playwright.batchpanel.taskNameOptional")}>
            <Input placeholder={`Batch_${new Date().toLocaleString()}`} />
          </Form.Item>
          <Form.Item
            name="requirements"
            label={t("playwright.batchpanel.requirementsLabel")}
            rules={[{ required: true, message: t('playwright.batchpanel.pleaseEnterReqs') }]}
          >
            <Input.TextArea rows={8} placeholder={`${t('playwright.batchpanel.batchHint')}\n${t('playwright.batchpanel.batchExample')}`} />
          </Form.Item>
        </Form>
        <Text type="secondary" style={{ fontSize: 12 }}>
          {t('playwright.batchpanel.multiApiHint')}
        </Text>
      </Modal>
    </div>
  )
}