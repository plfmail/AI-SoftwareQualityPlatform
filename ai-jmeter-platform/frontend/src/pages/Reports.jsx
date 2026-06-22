import React, { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Card, Table, Button, Tag, Space, Modal, message, Popconfirm,
  Empty, Input, Row, Col, Statistic, DatePicker, Select
} from 'antd'
import {
  DownloadOutlined, EyeOutlined, DeleteOutlined,
  FileTextOutlined, BarChartOutlined, SearchOutlined
} from '@ant-design/icons'
import { reportApi } from '../services/api'
import dayjs from 'dayjs'

const { RangePicker } = DatePicker

function Reports() {
  const { t } = useTranslation()
  const [reports, setReports] = useState([])
  const [loading, setLoading] = useState(false)
  const [viewModalVisible, setViewModalVisible] = useState(false)
  const [currentReport, setCurrentReport] = useState(null)
  const [reportContent, setReportContent] = useState('')
  const [searchText, setSearchText] = useState('')
  const [dateRange, setDateRange] = useState(null)
  const [reportTypeFilter, setReportTypeFilter] = useState('')
  const [userFilter, setUserFilter] = useState('')
  const [selectedRowKeys, setSelectedRowKeys] = useState([])

  useEffect(() => {
    fetchReports()
  }, [])

  const fetchReports = async () => {
    setLoading(true)
    try {
      const res = await reportApi.list()
      if (res.success) {
        setReports(res.reports)
      }
    } catch (error) {
      message.error(t('reports.fetchFailed'))
    } finally {
      setLoading(false)
    }
  }

  const getReportId = (record) => record.task_id || record.report_id || record.name || ''

  const handleView = async (record) => {
    try {
      const id = getReportId(record)
      const res = await reportApi.view(id)
      if (res.success) {
        setReportContent(res.content)
        setCurrentReport(record)
        setViewModalVisible(true)
      }
    } catch (error) {
      message.error(t('reports.loadReportFailed'))
    }
  }

  const handleDelete = async (id) => {
    try {
      const res = await reportApi.delete(id)
      if (res.success) {
        message.success(t('reports.deleteSuccess'))
        fetchReports()
      }
    } catch (error) {
      message.error(t('reports.deleteFailed'))
    }
  }

  const handleBatchDelete = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('reports.selectReportsToDelete'))
      return
    }
    try {
      for (const testId of selectedRowKeys) {
        await reportApi.delete(testId)
      }
      message.success(t('reports.deletedCountReports', { count: selectedRowKeys.length }))
      setSelectedRowKeys([])
      fetchReports()
    } catch (error) {
      message.error(t('reports.batchDeleteFailed'))
    }
  }

  const userOptions = [...new Set(reports.filter(r => r.created_by_name && r.created_by_name !== '-').map(r => r.created_by_name))]
  const filteredReports = reports.filter(report => {
    const matchType = !reportTypeFilter || report._type === reportTypeFilter
    const matchUser = !userFilter || report.created_by_name === userFilter
    const matchSearch = !searchText || (report.task_name || report.file_name || report.scan_name || '').toLowerCase().includes(searchText.toLowerCase())
    const matchDate = !dateRange || (
      dayjs(report.created_at).isAfter(dateRange[0]) &&
      dayjs(report.created_at).isBefore(dateRange[1])
    )
    return matchType && matchUser && matchSearch && matchDate
  })

  const columns = [
    {
      title: t('reports.reportName'),
      dataIndex: 'task_name',
      key: 'task_name',
      render: (text, record) => (
        <Space>
          <FileTextOutlined style={{ color: '#1890ff' }} />
          <span>{record.task_name || record.file_name || record.scan_name || record.target || t('reports.unknown')}</span>
        </Space>
      )
    },
    {
      title: t('reports.createdBy'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 100,
      align: 'center',
      render: (name) => name || '-'
    },
    {
      title: t('reports.status'),
      dataIndex: 'status',
      key: 'status',
      width: 80,
      align: 'center',
      render: (s) => {
        const colors = { generated: 'blue', completed: 'success', running: 'processing', failed: 'error', stalled: 'warning', active: 'blue' }
        const labels = { generated: t('reports.statusGenerated'), completed: t('reports.statusCompleted'), running: t('reports.statusRunning'), failed: t('reports.statusFailed'), stalled: t('reports.statusStalled'), active: t('reports.statusGenerated') }
        return <Tag color={colors[s] || 'default'} style={{ fontSize: 12, margin: 0 }}>{labels[s] || s || '-'}</Tag>
      }
    },
    {
      title: t('reports.generatedTime'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (time) => dayjs(time).format('YYYY-MM-DD HH:mm:ss'),
      sorter: (a, b) => dayjs(a.created_at).unix() - dayjs(b.created_at).unix()
    },
    {
      title: t('reports.actions'),
      key: 'action',
      width: 220,
      render: (_, record) => (
        <Space>
          <Button
            icon={<EyeOutlined />}
            size="small"
            onClick={() => handleView(record)}
          >
            {t('reports.preview')}
          </Button>
          <Button
            icon={<DownloadOutlined />}
            size="small"
            href={reportApi.download(getReportId(record))}
          >
            HTML
          </Button>
          <Popconfirm
            title={t('reports.confirmDelete')}
            description={t('reports.confirmDeleteMsg')}
            onConfirm={() => handleDelete(getReportId(record))}
            okText={t('reports.deleteBtn')}
            cancelText={t('reports.cancel')}
          >
            <Button
              icon={<DeleteOutlined />}
              size="small"
              danger
            />
          </Popconfirm>
        </Space>
      )
    }
  ]

  return (
    <div className="fade-in">
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title={t('reports.totalReports')}
              value={reports.length}
              prefix={<FileTextOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title={t('reports.todayGenerated')}
              value={reports.filter(r => dayjs(r.created_at).isSame(dayjs(), 'day')).length}
              prefix={<BarChartOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title={t('reports.weekGenerated')}
              value={reports.filter(r => dayjs(r.created_at).isAfter(dayjs().subtract(7, 'day'))).length}
              prefix={<BarChartOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
      </Row>

      <Card
        title={`📊 ${t('reports.reportCenter')}`}
        extra={
          <Space>
            {selectedRowKeys.length > 0 && (
              <>
                <Popconfirm title={t('reports.confirmDeleteSelected', { count: selectedRowKeys.length })} onConfirm={handleBatchDelete}>
                  <Button danger icon={<DeleteOutlined />} size="small">{t('reports.deleteSelected', { count: selectedRowKeys.length })}</Button>
                </Popconfirm>
              </>
            )}
            <Select
              allowClear
              placeholder={t('reports.filterCreatedBy')}
              value={userFilter}
              onChange={setUserFilter}
              style={{ width: 140 }}
              options={userOptions.map(u => ({ value: u, label: u }))}
            />
            <Select
              allowClear
              placeholder={t('reports.reportTypeFilter')}
              value={reportTypeFilter}
              onChange={setReportTypeFilter}
              style={{ width: 180 }}
              options={[
                { value: '', label: t('reports.allTypes') },
                { value: 'jmeter', label: t('reports.jmeterReport') },
                { value: 'nmap_scan', label: t('reports.nmapReport') },
                { value: 'nmap_api', label: t('reports.nmapApiReport') },
              ]}
            />
            <RangePicker
              onChange={setDateRange}
              style={{ width: 240 }}
            />
            <Input
              placeholder={t('reports.searchPlaceholder')}
              prefix={<SearchOutlined />}
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              style={{ width: 200 }}
              allowClear
            />
            <Button type="primary" onClick={fetchReports}>
              {t('reports.refresh')}
            </Button>
          </Space>
        }
      >
        <Table
          dataSource={filteredReports}
          columns={columns}
          rowKey={(record) => getReportId(record)}
          rowSelection={{
            selectedRowKeys,
            onChange: setSelectedRowKeys,
          }}
          loading={loading}
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `${t('reports.totalRecords', { total })}`
          }}
        />
      </Card>

      <Modal
        title={`📄 ${t('reports.reportPreview')}`}
        open={viewModalVisible}
        onCancel={() => setViewModalVisible(false)}
        width="90%"
        style={{ top: 20 }}
        footer={[
          <Button key="close" onClick={() => setViewModalVisible(false)}>
            {t('reports.close')}
          </Button>,
          <Button
            key="download"
            type="primary"
            icon={<DownloadOutlined />}
            href={currentReport ? reportApi.download(getReportId(currentReport)) : '#'}
          >
            {t('reports.downloadReport')}
          </Button>
        ]}
      >
        <div
          dangerouslySetInnerHTML={{ __html: reportContent }}
          style={{ maxHeight: '70vh', overflow: 'auto' }}
        />
      </Modal>
    </div>
  )
}

export default Reports
