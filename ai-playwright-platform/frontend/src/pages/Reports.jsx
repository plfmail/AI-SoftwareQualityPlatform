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
  const [selectedRowKeys, setSelectedRowKeys] = useState([])
  const [userFilter, setUserFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')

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
      message.error(t('playwright.reports.fetchReportsFailed'))
    } finally {
      setLoading(false)
    }
  }

  const handleView = async (record) => {
    try {
      const res = await reportApi.view(record.id)
      if (res.success) {
        setReportContent(res.content)
        setCurrentReport(record)
        setViewModalVisible(true)
      }
    } catch (error) {
      message.error(t('playwright.reports.loadReportFailed'))
    }
  }

  const handleDelete = async (id) => {
    try {
      const res = await reportApi.delete(id)
      if (res.success) {
        message.success(t('playwright.reports.deleteSuccess'))
        fetchReports()
      }
    } catch (error) {
      message.error(t('playwright.reports.deleteFailed'))
    }
  }

  const handleBatchDelete = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('playwright.reports.pleaseSelectReports'))
      return
    }
    try {
      for (const testId of selectedRowKeys) {
        await reportApi.delete(testId)
      }
      message.success(t('playwright.reports.batchDeleteSuccess', { count: selectedRowKeys.length }))
      setSelectedRowKeys([])
      fetchReports()
    } catch (error) {
      message.error(t('playwright.reports.batchDeleteFailed'))
    }
  }

  const handleBatchDownloadHtml = () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('playwright.reports.pleaseSelectToExport'))
      return
    }
    selectedRowKeys.forEach(testId => {
      window.open(reportApi.download(testId), '_blank')
    })
  }

  const handleBatchDownloadCsv = () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('playwright.reports.pleaseSelectToExport'))
      return
    }
    selectedRowKeys.forEach(testId => {
      window.open(reportApi.downloadCsv(testId), '_blank')
    })
  }

  const userOptions = [...new Set(reports.filter(r => r.created_by_name && r.created_by_name !== '-').map(r => r.created_by_name))]
  const filteredReports = reports.filter(report => {
    const matchSearch = !searchText || report.name.toLowerCase().includes(searchText.toLowerCase())
    const matchDate = !dateRange || (
      dayjs(report.created_at).isAfter(dateRange[0]) &&
      dayjs(report.created_at).isBefore(dateRange[1])
    )
    const matchUser = !userFilter || report.created_by_name === userFilter
    const matchType = !typeFilter || report.type === typeFilter
    return matchSearch && matchDate && matchUser && matchType
  })

  const columns = [
    {
      title: t('playwright.reports.reportName'),
      dataIndex: 'name',
      key: 'name',
      render: (text, record) => (
        <Space>
          <FileTextOutlined style={{ color: '#1890ff' }} />
          <span>{text}</span>
          <Tag color={record.type === 'playwright' ? 'blue' : 'green'}>{record.type === 'playwright' ? 'Playwright' : 'Pytest'}</Tag>
        </Space>
      )
    },
    {
      title: t('playwright.reports.createUser'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 100,
      align: 'center',
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    },
    {
      title: t('playwright.reports.status'),
      dataIndex: 'status',
      key: 'status',
      width: 80,
      align: 'center',
      render: (s) => {
        const colors = { generated: 'blue', completed: 'success', running: 'processing', failed: 'error', stalled: 'warning', active: 'blue' }
        const labels = { generated: t('playwright.reports.generated'), completed: t('playwright.dashboard.statusCompleted'), running: t('playwright.reports.running'), failed: t('playwright.dashboard.statusFailed'), stalled: t('playwright.reports.stalled'), active: t('playwright.reports.active') }
        return <Tag color={colors[s] || 'default'} style={{ fontSize: 12, margin: 0 }}>{labels[s] || s || '-'}</Tag>
      }
    },
    {
      title: t('playwright.reports.genTime'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 150,
      render: (time) => dayjs(time).format('YYYY-MM-DD HH:mm:ss'),
      sorter: (a, b) => dayjs(a.created_at).unix() - dayjs(b.created_at).unix()
    },
    {
      title: t('playwright.reports.action'),
      key: 'action',
      width: 180,
      render: (_, record) => (
        <Space>
          <Button
            icon={<EyeOutlined />}
            size="small"
            onClick={() => handleView(record)}
          >
            {t('playwright.reports.preview')}
          </Button>
          <Button
            icon={<DownloadOutlined />}
            size="small"
            href={reportApi.download(record.id)}
            target="_blank"
          >
            {t('playwright.reports.download')}
          </Button>
          <Popconfirm
            title={t("playwright.reports.confirmDeleteTitle")}
            description={t("playwright.reports.confirmDeleteDesc")}
            onConfirm={() => handleDelete(record.id)}
            okText={t("playwright.reports.delete")}
            cancelText={t("playwright.reports.cancel")}
            okButtonProps={{ danger: true }}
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
              title={t("playwright.reports.totalReports")}
              value={reports.length}
              prefix={<FileTextOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title={t("playwright.reports.todayGenerated")}
              value={reports.filter(r => dayjs(r.created_at).isSame(dayjs(), 'day')).length}
              prefix={<BarChartOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title={t("playwright.reports.weekGenerated")}
              value={reports.filter(r => dayjs(r.created_at).isAfter(dayjs().subtract(7, 'day'))).length}
              prefix={<BarChartOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
      </Row>

      <Card
        title={<>{t("playwright.reports.reportCenter")}</>}
        extra={
          <Space>
            {selectedRowKeys.length > 0 && (
              <>
                <Popconfirm title={t('playwright.reports.confirmDeleteSelected', { count: selectedRowKeys.length })} onConfirm={handleBatchDelete}>
                  <Button danger icon={<DeleteOutlined />} size="small">{t('playwright.reports.deleteSelected')}({selectedRowKeys.length})</Button>
                </Popconfirm>
                <Button icon={<DownloadOutlined />} size="small" onClick={handleBatchDownloadHtml}>{t('playwright.reports.exportHtml')}</Button>
                <Button icon={<BarChartOutlined />} size="small" onClick={handleBatchDownloadCsv}>{t('playwright.reports.exportCsv')}</Button>
              </>
            )}
            <Select
              allowClear
              placeholder={t("playwright.reports.userName")}
              value={userFilter}
              onChange={setUserFilter}
              style={{ width: 140 }}
              options={userOptions.map(u => ({ value: u, label: u }))}
            />
            <Select
              allowClear
              placeholder={t("playwright.reports.reportType")}
              value={typeFilter}
              onChange={setTypeFilter}
              style={{ width: 130 }}
              options={[
                { value: '', label: t('playwright.reports.allTypes') },
                { value: 'playwright', label: 'Playwright' },
                { value: 'pytest', label: 'Pytest' }
              ]}
            />
            <RangePicker
              onChange={setDateRange}
              style={{ width: 240 }}
            />
            <Input
              placeholder={t("playwright.reports.searchReport")}
              prefix={<SearchOutlined />}
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              style={{ width: 200 }}
              allowClear
            />
            <Button type="primary" onClick={fetchReports}>
              {t('playwright.reports.refresh')}
            </Button>
          </Space>
        }
      >
        <Table
          dataSource={filteredReports}
          columns={columns}
          rowKey="id"
          rowSelection={{
            selectedRowKeys,
            onChange: setSelectedRowKeys,
          }}
          loading={loading}
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `${t('playwright.reports.totalRecords', { total })}`
          }}
        />
      </Card>

      <Modal
        title={<>{t('playwright.reports.reportPreview')}</>}
        open={viewModalVisible}
        onCancel={() => setViewModalVisible(false)}
        width="90%"
        style={{ top: 20 }}
        footer={[
          <Button key="close" onClick={() => setViewModalVisible(false)}>
            {t('playwright.reports.close')}
          </Button>,
          <Button
            key="download"
            type="primary"
            icon={<DownloadOutlined />}
            href={currentReport ? reportApi.download(currentReport.id) : '#'}
          >
            {t('playwright.reports.downloadReport')}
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
