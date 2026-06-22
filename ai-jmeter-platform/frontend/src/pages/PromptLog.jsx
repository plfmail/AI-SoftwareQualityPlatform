import React, { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Card, Table, Tag, Select, Input, Button, DatePicker, Space, message, Modal, Tooltip, Upload } from 'antd'
import { FileTextOutlined, SearchOutlined, EyeOutlined, DeleteOutlined, DownloadOutlined, UploadOutlined } from '@ant-design/icons'
import { logApi } from '../services/api'

const { RangePicker } = DatePicker
const { TextArea } = Input

// PLATFORM_MAP inlined for i18n
// TYPE_MAP inlined for i18n

function PromptLog() {
  const { t } = useTranslation()
  const [loading, setLoading] = useState(false)
  const [data, setData] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [selectedRowKeys, setSelectedRowKeys] = useState([])
  const [detailModal, setDetailModal] = useState({ open: false, log: null, loading: false })

  const [filters, setFilters] = useState({
    platform: undefined,
    req_type: undefined,
    status: undefined,
    template_name: '',
    script_name: '',
    dateRange: null,
  })

  const buildParams = () => {
    const params = { page, per_page: pageSize }
    if (filters.platform) params.platform = filters.platform
    if (filters.req_type) params.req_type = filters.req_type
    if (filters.status) params.status = filters.status
    if (filters.template_name) params.template_name = filters.template_name
    if (filters.script_name) params.script_name = filters.script_name
    if (filters.dateRange && filters.dateRange.length === 2) {
      params.created_at_start = filters.dateRange[0].startOf('day').format('YYYY-MM-DD HH:mm:ss')
      params.created_at_end = filters.dateRange[1].endOf('day').format('YYYY-MM-DD HH:mm:ss')
    }
    return params
  }

  const fetchLogs = async () => {
    setLoading(true)
    try {
      const res = await logApi.list(buildParams())
      if (res.success) {
        setData(res.logs || [])
        setTotal(res.total || 0)
      }
    } catch {
      message.error(t('promptlog.loadFailed'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchLogs()
  }, [page, pageSize])

  const handleFilterChange = (key, value) => {
    setFilters(prev => ({ ...prev, [key]: value }))
    setPage(1)
  }

  const handleSearch = () => {
    setPage(1)
    fetchLogs()
  }

  const handleView = async (id) => {
    setDetailModal({ open: true, log: null, loading: true })
    try {
      const res = await logApi.get(id)
      if (res.success) {
        setDetailModal({ open: true, log: res.log, loading: false })
      }
    } catch {
      message.error(t('promptlog.fetchDetailFailed'))
      setDetailModal({ open: false, log: null, loading: false })
    }
  }

  const handleDelete = (id) => {
    Modal.confirm({
      title: t('promptlog.confirmDelete'),
      content: t('promptlog.confirmDeleteById', { id }),
      okText: t('promptlog.delete'),
      okType: 'danger',
      cancelText: t('promptlog.cancel'),
      onOk: async () => {
        try {
          const res = await logApi.delete(id)
          if (res.success) {
            message.success(t('promptlog.deleted'))
            fetchLogs()
          }
        } catch {
          message.error(t('promptlog.deleteFailed'))
        }
      }
    })
  }

  const handleBatchDelete = () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('promptlog.selectToDelete'))
      return
    }
    Modal.confirm({
      title: t('promptlog.batchDelete'),
      content: t('promptlog.confirmBatchDelete', { count: selectedRowKeys.length }),
      okText: t('promptlog.delete'),
      okType: 'danger',
      cancelText: t('promptlog.cancel'),
      onOk: async () => {
        try {
          for (const id of selectedRowKeys) {
            await logApi.delete(id)
          }
          message.success(t('promptlog.deletedCountLogs', { count: selectedRowKeys.length }))
          setSelectedRowKeys([])
          fetchLogs()
        } catch {
          message.error(t('promptlog.batchDeleteFailed'))
        }
      }
    })
  }

  const handleExport = () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('promptlog.selectToExport'))
      return
    }
    const selectedData = data.filter(item => selectedRowKeys.includes(item.id))
    const header = [
      'ID', t('promptlog.platform'), t('promptlog.requestType'), t('promptlog.aiModel'),
      t('promptlog.createdBy'), t('promptlog.templateName'), t('promptlog.scriptName'),
      t('promptlog.durationMs'), t('promptlog.createdAt')
    ].join(',')
    const rows = selectedData.map(item =>
      `${item.id},${item.platform === 'jmeter' ? t('promptlog.platformJmeter') : t('promptlog.platformNmap')},${{'generate': t('promptlog.typeGenerate'), 'execute': t('promptlog.typeExecute'), 'batch_generate': t('promptlog.typeBatchGenerate')}[item.req_type] || item.req_type},${item.model || ''},${item.created_by || ''},${item.template_name || ''},${item.script_name || ''},${item.duration_ms || ''},${item.created_at || ''}`
    )
    const csv = '\uFEFF' + [header, ...rows].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `prompt_logs_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
    message.success(t('promptlog.exportedCountLogs', { count: selectedData.length }))
  }

  const handleImport = (file) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const text = e.target.result
        const lines = text.split('\n').filter(l => l.trim())
        if (lines.length < 2) {
          message.warning(t('promptlog.fileFormatInvalid'))
          return
        }
        message.success(t('promptlog.importReadData', { count: lines.length - 1 }))
      } catch {
        message.error(t('promptlog.fileParseFailed'))
      }
    }
    reader.readAsText(file)
    return false
  }

  const rowSelection = {
    selectedRowKeys,
    onChange: (keys) => setSelectedRowKeys(keys),
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    {
      title: t('promptlog.platform'), dataIndex: 'platform', key: 'platform', width: 90,
      render: (v) => {
        const colors = { jmeter: 'blue', nmap: 'orange' }
        const labels = { jmeter: t('promptlog.platformJmeter'), nmap: t('promptlog.platformNmap') }
        return <Tag color={colors[v] || 'default'}>{labels[v] || v}</Tag>
      }
    },
    {
      title: t('promptlog.requestType'), dataIndex: 'req_type', key: 'req_type', width: 90,
      render: (v) => ({ generate: t('promptlog.typeGenerate'), execute: t('promptlog.typeExecute'), batch_generate: t('promptlog.typeBatchGenerate'), analyze: t('promptlog.typeAnalyze'), generate_api_test: t('promptlog.typeApiTest'), batch_execute: t('promptlog.typeBatchExecute') }[v] || v)
    },
    { title: t('promptlog.relatedId'), dataIndex: 'req_id', key: 'req_id', width: 80, ellipsis: true },
    { title: t('promptlog.aiModel'), dataIndex: 'model', key: 'model', width: 100 },
    { title: t('promptlog.createdBy'), dataIndex: 'created_by', key: 'created_by', width: 90, render: (v) => v || '-' },
    { title: t('promptlog.templateName'), dataIndex: 'template_name', key: 'template_name', width: 140, render: (v) => (v && v.startsWith('default_')) ? t('promptlog.noTemplate') : (v || '-') },
    { title: t('promptlog.scriptName'), dataIndex: 'script_name', key: 'script_name', width: 120 },
    {
      title: t('promptlog.status'), dataIndex: 'status', key: 'status', width: 80,
      render: (v) => {
        if (!v) return <Tag>{t('promptlog.statusWaiting')}</Tag>
        if (v === 'success') return <Tag color="success">{t('promptlog.statusSuccess')}</Tag>
        if (v === 'failed') return <Tag color="error">{t('promptlog.statusFailed')}</Tag>
        return <Tag>{v}</Tag>
      }
    },
    {
      title: t('promptlog.errorReason'), dataIndex: 'error_message', key: 'error_message', width: 200,
      render: (v) => v ? <div style={{ color: '#ff4d4f', whiteSpace: 'normal', wordBreak: 'break-all' }}>{v}</div> : '-'
    },
    {
      title: t('promptlog.createdAt'), dataIndex: 'created_at', key: 'created_at', width: 180,
      render: (v) => v ? new Date(v).toLocaleString() : '-'
    },
    {
      title: t('promptlog.action'), key: 'action', width: 100, fixed: 'right',
      render: (_, record) => (
        <Space>
          <Tooltip title={t('promptlog.viewDetail')}>
            <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => handleView(record.id)} />
          </Tooltip>
          <Tooltip title={t('promptlog.delete')}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />} onClick={() => handleDelete(record.id)} />
          </Tooltip>
        </Space>
      )
    },
  ]

  return (
    <div style={{ padding: 24 }}>
      <Card
        title={
          <Space>
            <FileTextOutlined style={{ color: '#1890ff' }} />
            <span style={{ fontWeight: 600 }}>{t('promptlog.title')}</span>
          </Space>
        }
        bordered={false}
        style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
      >
        <Space wrap style={{ marginBottom: 16 }}>
          <Select
            allowClear
            placeholder={t('promptlog.platform')}
            style={{ width: 120 }}
            value={filters.platform}
            onChange={(v) => handleFilterChange('platform', v)}
            options={[
              { value: 'jmeter', label: t('promptlog.platformJmeter') },
              { value: 'nmap', label: t('promptlog.platformNmap') },
            ]}
          />
          <Select
            allowClear
            placeholder={t('promptlog.requestType')}
            style={{ width: 120 }}
            value={filters.req_type}
            onChange={(v) => handleFilterChange('req_type', v)}
            options={[
              { value: 'generate', label: t('promptlog.typeGenerate') },
              { value: 'execute', label: t('promptlog.typeExecute') },
              { value: 'batch_generate', label: t('promptlog.typeBatchGenerate') },
              { value: 'analyze', label: t('promptlog.typeAnalyze') },
              { value: 'generate_api_test', label: t('promptlog.typeApiTest') },
              { value: 'batch_execute', label: t('promptlog.typeBatchExecute') },
            ]}
          />
          <Input
            placeholder={t('promptlog.templateName')}
            style={{ width: 150 }}
            prefix={<SearchOutlined />}
            value={filters.template_name}
            onChange={(e) => handleFilterChange('template_name', e.target.value)}
            allowClear
          />
          <Input
            placeholder={t('promptlog.scriptName')}
            style={{ width: 150 }}
            prefix={<SearchOutlined />}
            value={filters.script_name}
            onChange={(e) => handleFilterChange('script_name', e.target.value)}
            allowClear
          />
          <Select
            allowClear
            placeholder={t('promptlog.status')}
            style={{ width: 100 }}
            value={filters.status}
            onChange={(v) => handleFilterChange('status', v)}
            options={[
              { value: 'success', label: t('promptlog.statusSuccess') },
              { value: 'failed', label: t('promptlog.statusFailed') },
            ]}
          />
          <RangePicker
            onChange={(dates) => handleFilterChange('dateRange', dates)}
          />
          <Button type="primary" icon={<SearchOutlined />} onClick={handleSearch}>{t('promptlog.search')}</Button>
        </Space>

        {selectedRowKeys.length > 0 && (
          <Space style={{ marginBottom: 12 }}>
            <span style={{ fontSize: 13, color: '#666' }}>{t('promptlog.selectedCount', { count: selectedRowKeys.length })}</span>
            <Upload beforeUpload={handleImport} showUploadList={false} accept=".csv,.json,.txt">
              <Button icon={<UploadOutlined />}>{t('promptlog.import')}</Button>
            </Upload>
            <Button icon={<DownloadOutlined />} onClick={handleExport}>{t('promptlog.export')}</Button>
            <Button danger icon={<DeleteOutlined />} onClick={handleBatchDelete}>{t('promptlog.delete')}</Button>
          </Space>
        )}

        <Table
          dataSource={data}
          columns={columns}
          rowKey="id"
          loading={loading}
          size="small"
          scroll={{ x: 1300 }}
          rowSelection={rowSelection}
          pagination={{
            current: page,
            pageSize,
            total,
            showSizeChanger: true,
            showTotal: (total) => t('promptlog.totalRecords', { count: total }),
            onChange: (p, ps) => { setPage(p); setPageSize(ps) }
          }}
        />
      </Card>

      <Modal
        title={t('promptlog.logDetail')}
        open={detailModal.open}
        onCancel={() => setDetailModal({ open: false, log: null, loading: false })}
        footer={null}
        width={800}
        loading={detailModal.loading}
      >
        {detailModal.log && (
          <Space direction="vertical" style={{ width: '100%' }} size={12}>
            <div>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>{t('promptlog.promptContent')}</div>
              <TextArea value={detailModal.log.req_prompt || ''} readOnly rows={8} style={{ fontSize: 12 }} />
            </div>
            <div>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>{t('promptlog.aiResponseContent')}</div>
              <TextArea value={detailModal.log.resp_content || ''} readOnly rows={8} style={{ fontSize: 12 }} />
            </div>
          </Space>
        )}
      </Modal>
    </div>
  )
}

export default PromptLog
