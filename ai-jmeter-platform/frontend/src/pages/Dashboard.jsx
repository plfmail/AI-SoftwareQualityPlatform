import React, { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Row, Col, Card, Statistic, Table, Tag, Progress, Empty, Spin, Segmented } from 'antd'
import {
  ExperimentOutlined,
  FileTextOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  ClockCircleOutlined,
  RocketOutlined,
  RadarChartOutlined
} from '@ant-design/icons'
import { dashboardApi, executeApi, nmapApi } from '../services/api'
import dayjs from 'dayjs'

function Dashboard() {
  const { t } = useTranslation()
  const statusConfig = {
    pending: { color: 'default', icon: <ClockCircleOutlined />, text: t('dashboard.pending') },
    validating: { color: 'processing', icon: <ClockCircleOutlined />, text: t('dashboard.validating') },
    running: { color: 'processing', icon: <RocketOutlined />, text: t('dashboard.running') },
    stalled: { color: 'warning', icon: <ClockCircleOutlined />, text: t('dashboard.stalled') },
    analyzing: { color: 'warning', icon: <ExperimentOutlined />, text: t('dashboard.analyzing') },
    reporting: { color: 'warning', icon: <FileTextOutlined />, text: t('dashboard.reporting') },
    completed: { color: 'success', icon: <CheckCircleOutlined />, text: t('dashboard.completed') },
    failed: { color: 'error', icon: <CloseCircleOutlined />, text: t('dashboard.failed') },
    stopped: { color: 'warning', icon: <CloseCircleOutlined />, text: t('dashboard.stopped') },
    timeout: { color: 'error', icon: <CloseCircleOutlined />, text: t('dashboard.timeout') }
  }

  const [tests, setTests] = useState([])
  const [loading, setLoading] = useState(true)
  const [segment, setSegment] = useState('total')
  const [stats, setStats] = useState({
    total: { total: 0, completed: 0, failed: 0, running: 0, stalled: 0 },
    jmeter: { total: 0, completed: 0, failed: 0, running: 0, stalled: 0 },
    nmap: { total: 0, completed: 0, failed: 0, running: 0, stalled: 0 },
    reportCount: 0
  })

  useEffect(() => {
    fetchStats()
    fetchTaskList()
    const interval = setInterval(fetchStats, 5000)
    return () => clearInterval(interval)
  }, [])

      const fetchStats = async () => {
    try {
      const res = await dashboardApi.stats()
      if (res.success) {
        setStats({
          total: res.total,
          jmeter: res.jmeter,
          nmap: res.nmap,
          reportCount: res.reports
        })
      }
    } catch (error) {
      console.error('获取统计失败:', error)
    }
  }

  const fetchTaskList = async () => {
    try {
      const testsRes = await executeApi.list()
      let nmapRes = { success: false, tasks: [] }
      try {
        nmapRes = await nmapApi.tasks(8)
      } catch (e) {}

      const merged = []
      if (testsRes.success) {
        testsRes.tests.forEach(t => merged.push({ ...t, task_type: 'jmeter' }))
      }
      if (nmapRes.success) {
        (nmapRes.tasks || []).forEach(t => merged.push({
          test_id: t.task_id,
          test_name: t.task_name,
          status: t.status,
          progress: t.progress,
          created_at: t.created_at,
          task_type: 'nmap'
        }))
      }
      merged.sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
      setTests(merged.slice(0, 8))
    } catch (error) {
      console.error('获取数据失败:', error)
    } finally {
      setLoading(false)
    }
  }

  const testColumns = [
    {
      title: t('dashboard.type'),
      dataIndex: 'task_type',
      key: 'task_type',
      width: 80,
      render: (type) => (
        <Tag color={type === 'jmeter' ? 'blue' : 'orange'}>
          {type === 'jmeter' ? 'JMeter' : 'Nmap'}
        </Tag>
      )
    },
    {
      title: t('dashboard.name'),
      dataIndex: 'test_name',
      key: 'test_name',
      ellipsis: true
    },
    {
      title: t('dashboard.status'),
      dataIndex: 'status',
      key: 'status',
      width: 120,
      render: (status) => {
        const config = statusConfig[status] || statusConfig.pending
        return (
          <Tag icon={config.icon} color={config.color}>
            {config.text}
          </Tag>
        )
      }
    },
    {
      title: t('dashboard.progress'),
      dataIndex: 'progress',
      key: 'progress',
      width: 120,
      render: (progress, record) => (
        record.status === 'running' || record.status === 'analyzing' || record.status === 'reporting' ? (
          <Progress percent={progress} size="small" status="active" />
        ) : (
          <Progress percent={progress} size="small" />
        )
      )
    },
    {
      title: t('dashboard.userName'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 100,
      align: 'center',
      render: (name) => name || '-'
    },
    {
      title: t('dashboard.time'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (time) => dayjs(time).format('MM-DD HH:mm:ss')
    }
  ]

  const currentStats = stats[segment] || stats.total

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '400px' }}>
        <Spin size="large" tip={t('dashboard.loading')} />
      </div>
    )
  }

  return (
    <div className="fade-in">
      <div style={{ marginBottom: 16 }}>
        <Segmented
          size="large"
          value={segment}
          onChange={setSegment}
          options={[
            {
              label: <span style={{ fontSize: 15, fontWeight: 600 }}><ExperimentOutlined style={{ color: '#1890ff', marginRight: 6 }} />{t('dashboard.all')}</span>,
              value: 'total'
            },
            {
              label: <span style={{ fontSize: 15, fontWeight: 600 }}><RocketOutlined style={{ color: '#faad14', marginRight: 6 }} />JMeter</span>,
              value: 'jmeter'
            },
            {
              label: <span style={{ fontSize: 15, fontWeight: 600 }}><RadarChartOutlined style={{ color: '#52c41a', marginRight: 6 }} />Nmap</span>,
              value: 'nmap'
            }
          ]}
        />
      </div>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12}>
          <Card bodyStyle={{ padding: '12px 16px' }}>
            <Statistic
              title={t('dashboard.completedCount')}
              value={currentStats.completed}
              prefix={<CheckCircleOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12}>
          <Card bodyStyle={{ padding: '12px 16px' }}>
            <Statistic
              title={t('dashboard.failedCount')}
              value={currentStats.failed}
              prefix={<CloseCircleOutlined />}
              valueStyle={{ color: '#f5222d' }}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 24 }}>
        <Col xs={24} lg={12}>
          <Card
            title={t('dashboard.recentTests')}
          >
            {tests.length > 0 ? (
              <Table
                dataSource={tests}
                columns={testColumns}
                rowKey="test_id"
                pagination={{ pageSize: 8, showTotal: (total) => `${t('dashboard.totalItems', { total })}` }}
                size="small"
              />
            ) : (
              <Empty description={t('dashboard.noTests')} />
            )}
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card
            title={t('dashboard.testStatus')}
          >
            <Row gutter={[16, 16]} justify="center">
              <Col span={12} style={{ display: 'flex', justifyContent: 'center' }}>
                <div style={{
                  width: '100%',
                  maxWidth: 180,
                  aspectRatio: '1 / 1',
                  borderRadius: '50%',
                  background: 'linear-gradient(135deg, #e6f7ff 0%, #bae7ff 100%)',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  boxShadow: '0 4px 12px rgba(24,144,255,0.15)'
                }}>
                  <RocketOutlined style={{ fontSize: 28, color: '#1890ff', marginBottom: 8 }} />
                  <div style={{ fontSize: 13, color: '#595959', fontWeight: 500 }}>JMeter</div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: '#1890ff', lineHeight: 1.2 }}>{stats.jmeter.total}</div>
                  <div style={{ fontSize: 12, color: '#52c41a' }}>{t('dashboard.done')} {stats.jmeter.completed}</div>
                  <div style={{ fontSize: 12, color: '#f5222d' }}>{t('dashboard.failShort')} {stats.jmeter.failed}</div>
                </div>
              </Col>
              <Col span={12} style={{ display: 'flex', justifyContent: 'center' }}>
                <div style={{
                  width: '100%',
                  maxWidth: 180,
                  aspectRatio: '1 / 1',
                  borderRadius: '50%',
                  background: 'linear-gradient(135deg, #fff7e6 0%, #ffd591 100%)',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  boxShadow: '0 4px 12px rgba(250,173,20,0.15)'
                }}>
                  <RadarChartOutlined style={{ fontSize: 28, color: '#fa8c16', marginBottom: 8 }} />
                  <div style={{ fontSize: 13, color: '#595959', fontWeight: 500 }}>Nmap</div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: '#fa8c16', lineHeight: 1.2 }}>{stats.nmap.total}</div>
                  <div style={{ fontSize: 12, color: '#52c41a' }}>{t('dashboard.done')} {stats.nmap.completed}</div>
                  <div style={{ fontSize: 12, color: '#f5222d' }}>{t('dashboard.failShort')} {stats.nmap.failed}</div>
                </div>
              </Col>
            </Row>
          </Card>
        </Col>
      </Row>
    </div>
  )
}

export default Dashboard
