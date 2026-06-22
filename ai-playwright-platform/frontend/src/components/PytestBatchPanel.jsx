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
import { PyunitApi } from '../services/api'

const { Text } = Typography

export default function PytestBatchPanel() {
  const { t } = useTranslation()
  const STATUS_CONFIG = {
    running: { color: 'processing', icon: <SyncOutlined spin />, text: t('pytest.batchpanel.statusRunning') },
    completed: { color: 'success', icon: <CheckCircleOutlined />, text: t('pytest.batchpanel.statusCompleted') },
    stopped: { color: 'default', icon: <StopOutlined />, text: t('pytest.batchpanel.statusStopped') },
    failed: { color: 'error', icon: <CloseCircleOutlined />, text: t('pytest.batchpanel.statusFailed') },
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
      const res = await PyunitApi.batchList().catch(() => ({ items: [] }))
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
      const res = await PyunitApi.batchStop(batchId)
      if (res?.success) {
        message.success(t('pytest.batchpanel.stopped'))
        fetchBatches()
      } else {
        message.error(res?.error || t('pytest.batchpanel.stopFailed'))
      }
    } catch (e) {
      message.error(t('pytest.batchpanel.stopFailed'))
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
        const name = parts[0]?.trim() || `test_${Date.now()}`
        const requirement = parts.length > 1 ? parts[1]?.trim() : parts[0]?.trim()
        return { name, requirement }
      })
      if (!requirements.length) {
        message.warning(t('pytest.batchpanel.pleaseEnterOne'))
        return
      }
      setSubmitting(true)
      const res = await PyunitApi.batchGenerate({
        name: vals.name || `${t('playwright.testlab.pytestBatchGen')}_${Date.now()}`,
        requirements
      })
      if (res?.success) {
        message.success(t('pytest.batchpanel.submitSuccess', { total: res.total }))
        setCreateModalOpen(false)
        form.resetFields()
        fetchBatches()
      } else {
        message.error(res?.error || t('pytest.batchpanel.submitFailed'))
      }
    } catch (e) {
      message.error(e.message || t('pytest.batchpanel.submitFailed'))
    } finally {
      setSubmitting(false)
    }
  }

  const columns = [
    {
      title: t('pytest.batchpanel.taskName'),
      dataIndex: 'name',
      key: 'name',
      render: (v, r) => (
        <Space direction="vertical" size={0}>
          <Text strong style={{ fontSize: 14 }}>{v || t('pytest.batchpanel.noName')}</Text>
          <Text type="secondary" style={{ fontSize: 12 }}>{(r.id || r.batch_id)}</Text>
        </Space>
      )
    },
    {
      title: t('pytest.batchpanel.status'),
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (v) => {
        const cfg = STATUS_CONFIG[v] || STATUS_CONFIG.stopped
        return <Tag icon={cfg.icon} color={cfg.color}>{cfg.text}</Tag>
      }
    },
    {
      title: t('pytest.batchpanel.progress'),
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
      title: t('pytest.batchpanel.createTime'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 160,
      render: v => v ? new Date(v).toLocaleString('zh-CN', { hour12: false }) : '-'
    },
    {
      title: t('pytest.batchpanel.action'),
      key: 'action',
      width: 90,
      render: (_, r) => (
        r.status === 'running' ? (
          <Popconfirm
            title={t("pytest.batchpanel.confirmStop")}
            onConfirm={() => handleStop(r.id || r.batch_id)}
            okText={t("pytest.batchpanel.confirm")}
            cancelText={t("pytest.batchpanel.cancel")}
          >
            <Button size="small" danger icon={<StopOutlined />} loading={stopping[r.id || r.batch_id]}>
              {t('pytest.batchpanel.stop')}
            </Button>
          </Popconfirm>
        ) : (
          <Button size="small" disabled icon={<StopOutlined />}>{t('pytest.batchpanel.stop')}</Button>
        )
      )
    }
  ]

  return (
    <div style={{ padding: '0 4px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <Space>
          <Text type="secondary" style={{ fontSize: 13 }}>
            {t('pytest.batchpanel.totalRecords', { count: batches.length })}
          </Text>
          <Button size="small" icon={<ReloadOutlined />} onClick={fetchBatches} loading={loading}>
            {t('pytest.batchpanel.refresh')}
          </Button>
        </Space>
        <Button type="primary" size="small" icon={<PlusOutlined />} onClick={() => setCreateModalOpen(true)}>
          {t('pytest.batchpanel.newBatchGenerate')}
        </Button>
      </div>

      <Table
        dataSource={batches}
        columns={columns}
        rowKey={(r) => r.id || r.batch_id}
        size="small"
        pagination={{ pageSize: 10, size: 'small' }}
        locale={{ emptyText: <Empty description={t("pytest.batchpanel.noBatchRecords")} /> }}
        loading={loading && batches.length === 0}
      />

      <Modal
        title={t("pytest.batchpanel.createBatchTitle")}
        open={createModalOpen}
        onCancel={() => { setCreateModalOpen(false); form.resetFields() }}
        onOk={handleCreateBatch}
        okText={t("pytest.batchpanel.submitBatch")}
        confirmLoading={submitting}
        width={600}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label={t("pytest.batchpanel.taskNameOptional")}>
            <Input placeholder={`Pytest_${new Date().toLocaleString()}`} />
          </Form.Item>
          <Form.Item
            name="requirements"
            label={t("pytest.batchpanel.requirementsLabel")}
            rules={[{ required: true, message: t('pytest.batchpanel.pleaseEnterReqs') }]}
          >
            <Input.TextArea rows={8} placeholder={`${t('pytest.batchpanel.batchHint')}\n${t('pytest.batchpanel.pytestExample')}`} />
          </Form.Item>
        </Form>
        <Text type="secondary" style={{ fontSize: 12 }}>
          {t('pytest.batchpanel.batchHint')}
        </Text>
      </Modal>
    </div>
  )
}
