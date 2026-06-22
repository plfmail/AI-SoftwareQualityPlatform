import React, { useState, useEffect, useCallback, useRef, useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { Table, Tag, Button, Space, Typography, Spin, Empty, message, Popconfirm, Badge, Modal, Form, Input } from 'antd'
import { ReloadOutlined, StopOutlined, PlayCircleOutlined, CheckCircleOutlined, CloseCircleOutlined, SyncOutlined, PlusOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'
import { executeApi, scriptApi, nmapApi } from '../services/api'

const { Text } = Typography

const API_BY_TYPE = {
  jmeter: { generate: scriptApi.batchGenerate, list: scriptApi.batchGenList, stop: scriptApi.batchStop, execList: executeApi.batchList, execStop: executeApi.batchStop, label: 'JMeter' },
  nmap: { generate: nmapApi.batchGenerate, list: nmapApi.batchList, stop: nmapApi.batchStop, execList: null, execStop: null, label: 'Nmap' },
}

const STATUS_CONFIG = {
  running: { color: 'processing', icon: <SyncOutlined spin /> },
  completed: { color: 'success', icon: <CheckCircleOutlined /> },
  stopped: { color: 'default', icon: <StopOutlined /> },
  failed: { color: 'error', icon: <CloseCircleOutlined /> },
}

export default function BatchHistoryPanel({ serviceType = 'jmeter' }) {
  const { t } = useTranslation()
  const [batches, setBatches] = useState([])
  const [loading, setLoading] = useState(false)
  const [stopping, setStopping] = useState({})
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [form] = Form.useForm()
  const timerRef = useRef(null)

  const handleCreateBatch = async (vals) => {
    setSubmitting(true)
    const api = API_BY_TYPE[serviceType] || API_BY_TYPE.jmeter
    try {
      const lines = (vals.requirements || '').trim().split('\n').filter(l => l.trim())
      const requirements = lines.map(line => {
        const idx = line.indexOf('|')
        if (idx === -1) return { name: '', requirement: line.trim() }
        return { name: line.slice(0, idx).trim(), requirement: line.slice(idx + 1).trim() }
      }).filter(r => r.requirement)

      if (requirements.length === 0) {
        message.error(t('batchHistory.pleaseEnterRequirement'))
        setSubmitting(false)
        return
      }
      if (requirements.length > 50) {
        message.error(t('batchHistory.maxLimit'))
        setSubmitting(false)
        return
      }

      const res = await api.generate({
        name: vals.name || `${api.label}_${dayjs().format('MM-DD HH:mm')}`,
        requirements,
      })
      if (res.success || res?.data?.success) {
        message.success(t('batchHistory.submittedBatch', { count: requirements.length }))
        setCreateModalOpen(false)
        form.resetFields()
        fetchBatches()
      } else {
        message.error(res.error || res?.data?.error || t('batchHistory.submitFailed'))
      }
    } catch (e) {
      message.error(t('batchHistory.submitFailed'))
    } finally {
      setSubmitting(false)
    }
  }

  const fetchBatches = useCallback(async () => {
    const api = API_BY_TYPE[serviceType] || API_BY_TYPE.jmeter
    try {
      const promises = [api.list().catch(() => ({ data: { batches: [] } }))]
      if (api.execList) {
        promises.push(api.execList().catch(() => ({ data: { batches: [] } })))
      }
      const results = await Promise.all(promises)

      const genBatches = (results[0]?.data?.batches || []).map(b => ({ ...b, _type: 'generate', _type_label: api.label === 'Nmap' ? t('batchHistory.nmapBatchGen') : t('batchHistory.jmeterBatchGen') }))
      let all = [...genBatches]

      if (api.execList && results[1]) {
        const execBatches = (results[1]?.data?.batches || []).map(b => ({ ...b, _type: 'execute', _type_label: api.label === 'Nmap' ? t('batchHistory.nmapBatchExec') : t('batchHistory.jmeterBatchExec') }))
        all = [...all, ...execBatches]
      }

      all.sort((a, b) => {
        const ta = a.created_at || ''
        const tb = b.created_at || ''
        return tb.localeCompare(ta)
      })

      setBatches(all)

      const hasRunning = all.some(b => b.status === 'running')
      if (hasRunning && !timerRef.current) {
        timerRef.current = setTimeout(() => fetchBatches(), 3000)
      } else if (!hasRunning && timerRef.current) {
        clearTimeout(timerRef.current)
        timerRef.current = null
      }
    } catch (e) {
      console.error('fetchBatches error', e)
    }
  }, [serviceType])

  useEffect(() => {
    setLoading(true)
    fetchBatches().finally(() => setLoading(false))

    const iv = setInterval(fetchBatches, 15000)
    return () => {
      clearInterval(iv)
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [fetchBatches])

  const handleStop = async (record) => {
    setStopping(prev => ({ ...prev, [record.batch_id]: true }))
    const api = API_BY_TYPE[serviceType] || API_BY_TYPE.jmeter
    try {
      const stopFn = record._type === 'execute' ? api.execStop : api.stop
      if (!stopFn) {
        message.error(t('batchHistory.unsupportedStop'))
        setStopping(prev => ({ ...prev, [record.batch_id]: false }))
        return
      }
      const res = await stopFn(record.batch_id)
      if (res?.data?.success || res?.success) {
        message.success(t('batchHistory.stopped'))
        fetchBatches()
      } else {
        message.error(res?.data?.error || res?.error || t('batchHistory.stopFailed'))
      }
    } catch (e) {
      message.error(t('batchHistory.stopFailed'))
    } finally {
      setStopping(prev => ({ ...prev, [record.batch_id]: false }))
    }
  }

  const columns = useMemo(() => [
    {
      title: t('batchHistory.taskName'),
      dataIndex: 'name',
      key: 'name',
      render: (v, r) => (
        <Space direction="vertical" size={0}>
          <Text strong style={{ fontSize: 14 }}>{v || t('batchHistory.noName')}</Text>
          <Text type="secondary" style={{ fontSize: 12 }}>{r.batch_id}</Text>
        </Space>
      )
    },
    {
      title: t('batchHistory.type'),
      dataIndex: '_type_label',
      key: '_type',
      width: 90,
      render: v => <Tag color="blue">{v}</Tag>
    },
    {
      title: t('batchHistory.status'),
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (v) => {
        const cfg = STATUS_CONFIG[v] || STATUS_CONFIG.stopped
        const statusTextMap = { running: t('batchHistory.statusInProgress'), completed: t('batchHistory.statusCompleted'), stopped: t('batchHistory.statusStopped'), failed: t('batchHistory.statusFailed') }
        return (
          <Tag icon={cfg.icon} color={cfg.color}>{statusTextMap[v] || statusTextMap.stopped}</Tag>
        )
      }
    },
    {
      title: t('batchHistory.progress'),
      key: 'progress',
      width: 120,
      render: (_, r) => (
        <Space direction="vertical" size={0} style={{ width: '100%' }}>
          <Text style={{ fontSize: 13 }}>{r.current || 0} / {r.total || 0}</Text>
          {r.total > 0 && (
            <div style={{ background: '#f0f0f0', borderRadius: 4, height: 4, width: '100%' }}>
              <div style={{
                background: r.status === 'running' ? '#1890ff' : r.status === 'completed' ? '#52c41a' : '#d9d9d9',
                borderRadius: 4, height: 4,
                width: `${Math.round((r.current || 0) / r.total * 100)}%`
              }} />
            </div>
          )}
        </Space>
      )
    },
    {
      title: t('batchHistory.createTime'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 160,
      render: v => v ? new Date(v).toLocaleString('zh-CN', { hour12: false }) : '-'
    },
    {
      title: t('batchHistory.action'),
      key: 'action',
      width: 90,
      render: (_, r) => (
        r.status === 'running' ? (
          <Popconfirm
            title={t('batchHistory.confirmStop')}
            onConfirm={() => handleStop(r)}
            okText={t('batchHistory.confirm')}
            cancelText={t('batchHistory.cancel')}
          >
            <Button
              size="small"
              danger
              icon={<StopOutlined />}
              loading={stopping[r.batch_id]}
            >
              {t('batchHistory.stop')}
            </Button>
          </Popconfirm>
        ) : (
          <Button size="small" disabled icon={<StopOutlined />}>{t('batchHistory.stop')}</Button>
        )
      )
    }
  ], [t, stopping, handleStop])

  return (
    <div style={{ padding: '0 4px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <Text type="secondary" style={{ fontSize: 13 }}>
{t('batchHistory.recordCount', { count: batches.length })}
        </Text>
        <Space>
          <Button size="small" type="primary" icon={<PlusOutlined />} onClick={() => setCreateModalOpen(true)}>
{t('batchHistory.newBatch')}
          </Button>
          <Button size="small" icon={<ReloadOutlined />} onClick={fetchBatches} loading={loading}>
{t('batchHistory.refresh')}
          </Button>
        </Space>
      </div>

      <Table
        dataSource={batches}
        columns={columns}
        rowKey="batch_id"
        size="small"
        pagination={{ pageSize: 10, size: 'small' }}
        locale={{ emptyText: <Empty description={t('batchHistory.noRecords')} /> }}
      />

      <Modal
        title={t('batchHistory.newBatchGenTask', { type: (API_BY_TYPE[serviceType] || API_BY_TYPE.jmeter).label })}
        open={createModalOpen}
        onCancel={() => { setCreateModalOpen(false); form.resetFields() }}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleCreateBatch}>
          <Form.Item name="name" label={t('batchHistory.taskNameOptional')}>
            <Input placeholder={`${(API_BY_TYPE[serviceType] || API_BY_TYPE.jmeter).label}_${dayjs().format('YYYY-MM-DD HH:mm')}`} />
          </Form.Item>
          <Form.Item
            name="requirements"
            label={t('batchHistory.requirementList')}
            rules={[{ required: true, message: t('batchHistory.pleaseEnterRequirement') }]}
            extra={t('batchHistory.formatHelp')}
          >
            <Input.TextArea rows={8} placeholder={t('batchHistory.formatHelp')} />
          </Form.Item>
          <Form.Item style={{ marginBottom: 0, textAlign: 'right' }}>
            <Space>
              <Button onClick={() => { setCreateModalOpen(false); form.resetFields() }}>{t('batchHistory.cancel')}</Button>
              <Button type="primary" htmlType="submit" loading={submitting}>
                {t('batchHistory.submit')}
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}