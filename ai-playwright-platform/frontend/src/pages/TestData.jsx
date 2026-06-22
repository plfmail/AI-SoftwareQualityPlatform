import React, { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Row, Col, Card, Table, Button, Input, Upload, message, Space,
  Modal, Tag, Typography, Empty, Popconfirm, Tooltip, Divider
} from 'antd'
import {
  UploadOutlined, EyeOutlined,
  DeleteOutlined, DownloadOutlined,
  CodeOutlined, RocketOutlined, RadarChartOutlined,
  ReloadOutlined, SearchOutlined, FileTextOutlined
} from '@ant-design/icons'
import { scriptApi, PyunitApi, playwrightApi } from '../services/api'
import dayjs from 'dayjs'

const { Text } = Typography

function TestData() {
  const { t } = useTranslation()
  // ===== 脚本库状态 =====
  const [scripts, setScripts] = useState([])
  const [PyunitScripts, setPyunitScripts] = useState([])
  const [scriptLoading, setScriptLoading] = useState(false)
  const [PyunitLoading, setPyunitLoading] = useState(false)
  const [scriptSearch, setScriptSearch] = useState('')
  const [PyunitSearch, setPyunitSearch] = useState('')
  const [scriptViewVisible, setScriptViewVisible] = useState(false)
  const [scriptViewContent, setScriptViewContent] = useState('')
  const [importModalVisible, setImportModalVisible] = useState(false)
  const [PyunitImportModalVisible, setPyunitImportModalVisible] = useState(false)
  const [PyunitScriptViewVisible, setPyunitScriptViewVisible] = useState(false)
  const [PyunitScriptViewContent, setPyunitScriptViewContent] = useState('')
  const [selectedScriptKeys, setSelectedScriptKeys] = useState([])
  const [selectedPyunitKeys, setSelectedPyunitKeys] = useState([])

  useEffect(() => {
    fetchScripts()
    fetchPyunitScripts()
  }, [])

  // ===== 脚本库 API =====
  const fetchScripts = async (keyword = '') => {
    setScriptLoading(true)
    try {
      const res = await playwrightApi.list(keyword)
      if (res.success) setScripts(res.scripts || [])
    } catch (e) {
      console.error('Failed to fetch scripts:', e)
    } finally {
      setScriptLoading(false)
    }
  }

  const fetchPyunitScripts = async (keyword = '') => {
    setPyunitLoading(true)
    try {
      const res = await PyunitApi.list(keyword)
      if (res.success) setPyunitScripts(res.scripts || [])
    } catch (e) {
      console.error('Failed to fetch unit test scripts:', e)
    } finally {
      setPyunitLoading(false)
    }
  }
  const handlePyunitViewScript = async (record) => {
    try {
      const res = await PyunitApi.get(record.script_id)
      if (res.success) {
        setPyunitScriptViewContent(res.record?.content || res.content || t('playwright.testdata.cannotRead'))
        setPyunitScriptViewVisible(true)
      }
    } catch (e) {
      message.error(t('playwright.testdata.loadContentFailed'))
    }
  }

  const handleViewScript = async (record) => {
    try {
      const res = await playwrightApi.get(record.script_id || record.name)
      if (res.success) {
        setScriptViewContent(res.record?.content || t('playwright.testdata.cannotRead'))
        setScriptViewVisible(true)
      }
    } catch (e) {
      message.error(t('playwright.testdata.loadContentFailed'))
    }
  }

  const handleDeleteScript = async (record) => {
    try {
      await playwrightApi.delete(record.script_id || record.name)
      message.success(t('playwright.testdata.scriptDeleted'))
      fetchScripts(scriptSearch)
    } catch (e) {
      message.error(t('playwright.testdata.deleteFailed') + e.message)
    }
  }

  const handleBatchDeleteScripts = async () => {
    if (selectedScriptKeys.length === 0) {
      message.warning(t('playwright.testdata.pleaseSelectScripts'))
      return
    }
    try {
      for (const key of selectedScriptKeys) {
        await scriptApi.delete(key)
      }
      message.success(t('playwright.testdata.batchDeleteSuccess', { count: selectedScriptKeys.length }))
      setSelectedScriptKeys([])
      fetchScripts(scriptSearch)
    } catch (e) {
      message.error(t('playwright.testdata.batchDeleteFailed') + e.message)
    }
  }

  const handleBatchDeletePyunit = async () => {
    if (selectedPyunitKeys.length === 0) {
      message.warning(t('playwright.testdata.pleaseSelectScripts'))
      return
    }
    try {
      for (const key of selectedPyunitKeys) {
        await PyunitApi.delete(key)
      }
      message.success(t('playwright.testdata.batchDeleteSuccess', { count: selectedPyunitKeys.length }))
      setSelectedPyunitKeys([])
      fetchPyunitScripts(PyunitSearch)
    } catch (e) {
      message.error(t('playwright.testdata.batchDeleteFailed') + e.message)
    }
  }

  const handleExportNames = () => {
    if (selectedScriptKeys.length === 0) {
      message.warning(t('playwright.testdata.pleaseSelectScripts'))
      return
    }
    const names = scripts.filter(s => selectedScriptKeys.includes(s.script_id || s.name)).map(s => s.name).filter(Boolean)
    const blob = new Blob([names.join('\n')], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `playwright_script_names_${dayjs().format('YYYYMMDD_HHmmss')}.txt`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    message.success(t('playwright.testdata.exportedNames', { count: names.length }))
  }

  const handleExportPyunitNames = () => {
    if (selectedPyunitKeys.length === 0) {
      message.warning(t('playwright.testdata.pleaseSelectScripts'))
      return
    }
    const names = PyunitScripts.filter(s => selectedPyunitKeys.includes(s.script_id)).map(s => s.name).filter(Boolean)
    const blob = new Blob([names.join('\n')], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `pytest_script_names_${dayjs().format('YYYYMMDD_HHmmss')}.txt`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    message.success(t('playwright.testdata.exportedNames', { count: names.length }))
  }

  const scriptColumns = [
    {
      title: t('playwright.testdata.scriptName'),
      dataIndex: 'name',
      key: 'name',
      width: 320,
      ellipsis: true,
      render: (text) => (
        <Tooltip title={text}>
          <span style={{ fontWeight: 500 }}>{text}</span>
        </Tooltip>
      )
    },
    {
      title: t('playwright.testdata.view'),
      key: 'view',
      width: 60,
      align: 'center',
      render: (_, record) => <Button icon={<EyeOutlined />} size="small" onClick={() => handleViewScript(record)} />
    },
    {
      title: t('playwright.testdata.status'),
      dataIndex: 'status',
      key: 'status',
      width: 60,
      align: 'center',
      render: (s) => {
        const colors = { generated: 'blue', completed: 'success', running: 'processing', failed: 'error', stalled: 'warning', active: 'blue' }
        const labels = { generated: t('playwright.testdata.generated'), completed: t('playwright.dashboard.statusCompleted'), running: t('playwright.testdata.running'), failed: t('playwright.dashboard.statusFailed'), stalled: t('playwright.testdata.stalled'), active: t('playwright.testdata.generated') }
        return <Tag color={colors[s] || 'default'} style={{ fontSize: 12, margin: 0 }}>{labels[s] || s || '-'}</Tag>
      }
    },
    {
      title: t('playwright.testdata.time'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 60,
      align: 'center',
      render: (t) => <span style={{ color: '#666' }}>{t ? dayjs(t).format('MM-DD HH:mm') : '-'}</span>
    },
    {
      title: t('playwright.testdata.userName'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 60,
      align: 'center',
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    },
  ]

  const PyunitColumns = [
    {
      title: t('playwright.testdata.scriptName'),
      dataIndex: 'name',
      key: 'name',
      width: 320,
      ellipsis: true,
      render: (text) => <span style={{ fontWeight: 500 }}>{text}</span>
    },
    {
      title: t('playwright.testdata.view'),
      key: 'view',
      width: 60,
      align: 'center',
      render: (_, record) => <Button icon={<EyeOutlined />} size="small" onClick={() => handlePyunitViewScript(record)} />
    },
    {
      title: t('playwright.testdata.status'),
      dataIndex: 'status',
      key: 'status',
      width: 60,
      align: 'center',
      render: (s) => {
        const colors = { generated: 'blue', completed: 'success', running: 'processing', failed: 'error', stalled: 'warning', active: 'blue' }
        const labels = { generated: t('playwright.testdata.generated'), completed: t('playwright.dashboard.statusCompleted'), running: t('playwright.testdata.running'), failed: t('playwright.dashboard.statusFailed'), stalled: t('playwright.testdata.stalled'), active: t('playwright.testdata.generated') }
        return <Tag color={colors[s] || 'default'} style={{ fontSize: 12, margin: 0 }}>{labels[s] || s || '-'}</Tag>
      }
    },
    {
      title: t('playwright.testdata.userName'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 60,
      align: 'center',
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    },
    {
      title: t('playwright.testdata.time'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 60,
      align: 'center',
      render: (t) => <span style={{ color: '#666' }}>{t ? dayjs(t).format('MM-DD HH:mm') : '-'}</span>
    }
  ]

  return (
    <div className="fade-in">
      <Row gutter={[16, 16]} align="stretch">
        {/* Playwright脚本库 */}
        <Col xs={24} style={{ display: 'flex' }}>
          <Card
            title={
              <Space>
                <CodeOutlined style={{ color: '#1890ff', fontSize: 18 }} />
                <span style={{ fontWeight: 600 }}>{t('playwright.testdata.playwrightScriptLib')}</span>
                <Tag color="blue">{scripts.length + PyunitScripts.length}</Tag>
              </Space>
            }
            bordered={false}
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', flex: 1, display: 'flex', flexDirection: 'column' }}
            bodyStyle={{ flex: 1, display: 'flex', flexDirection: 'column' }}
          >
            {/* Playwright 脚本 */}
            <div style={{ marginBottom: 16 }}>
              <Space style={{ width: '100%', justifyContent: 'space-between', marginBottom: 8 }}>
                <Space>
                  <RocketOutlined style={{ color: '#faad14' }} />
                  <Text strong>{t('playwright.testdata.playwrightScript')}</Text>
                  <Tag color="blue">{scripts.length}</Tag>
                </Space>
                <Space>
                  {selectedScriptKeys.length > 0 && (
                    <><Popconfirm title={t('playwright.testdata.confirmDeleteScripts', { count: selectedScriptKeys.length })} onConfirm={handleBatchDeleteScripts}>
                      <Button size="small" danger icon={<DeleteOutlined />}>{t('playwright.testdata.deleteSelected')}({selectedScriptKeys.length})</Button>
                    </Popconfirm>
                    <Button size="small" icon={<FileTextOutlined />} onClick={handleExportNames}>导出名称</Button></>
                  )}
                  <Button icon={<UploadOutlined />} size="small" onClick={() => setImportModalVisible(true)}>{t('playwright.testdata.import')}</Button>
                  <Button icon={<ReloadOutlined />} size="small" onClick={() => fetchScripts(scriptSearch)} />
                </Space>
              </Space>
              <Input
                prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
                placeholder={t("playwright.testdata.searchScript")}
                size="small"
                value={scriptSearch}
                onChange={(e) => { setScriptSearch(e.target.value); fetchScripts(e.target.value) }}
                style={{ marginBottom: 8 }}
              />
              <Table
                dataSource={scripts}
                columns={scriptColumns}
                rowKey={(r) => r.script_id || r.name}
                rowSelection={{
                  selectedRowKeys: selectedScriptKeys,
                  onChange: (keys) => setSelectedScriptKeys(keys),
                }}
                size="small"
                loading={scriptLoading}
                pagination={{ pageSize: 5, size: 'small', showSizeChanger: false }}
                locale={{ emptyText: <Empty description={t("playwright.testdata.noPlaywrightScript")} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
              />
            </div>

            <Divider style={{ margin: '12px 0' }} />

            {/* 单元测试代码 */}
            <div>
              <Space style={{ width: '100%', justifyContent: 'space-between', marginBottom: 8 }}>
                <Space>
                  <RadarChartOutlined style={{ color: '#52c41a' }} />
                  <Text strong>{t('playwright.testdata.pyunitCodeLib')}</Text>
                  <Tag color="green">{PyunitScripts.length}</Tag>
                </Space>
                <Space>
                  {selectedPyunitKeys.length > 0 && (
                    <><Popconfirm title={t('playwright.testdata.confirmDeleteScripts', { count: selectedPyunitKeys.length })} onConfirm={handleBatchDeletePyunit}>
                      <Button size="small" danger icon={<DeleteOutlined />}>{t('playwright.testdata.deleteSelected')}({selectedPyunitKeys.length})</Button>
                    </Popconfirm>
                    <Button size="small" icon={<FileTextOutlined />} onClick={handleExportPyunitNames}>导出名称</Button></>
                  )}
                  <Button icon={<UploadOutlined />} size="small" onClick={() => setPyunitImportModalVisible(true)}>{t('playwright.testdata.import')}</Button>
                  <Button icon={<ReloadOutlined />} size="small" onClick={() => fetchPyunitScripts(PyunitSearch)} />
                </Space>
              </Space>
              <Input
                prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
                placeholder={t("playwright.testdata.searchScript")}
                size="small"
                value={PyunitSearch}
                onChange={(e) => { setPyunitSearch(e.target.value); fetchPyunitScripts(e.target.value) }}
                style={{ marginBottom: 8 }}
              />
              <Table
                dataSource={PyunitScripts}
                columns={PyunitColumns}
                rowKey="script_id"
                rowSelection={{
                  selectedRowKeys: selectedPyunitKeys,
                  onChange: (keys) => setSelectedPyunitKeys(keys),
                }}
                size="small"
                loading={PyunitLoading}
                pagination={{ pageSize: 5, size: 'small', showSizeChanger: false }}
                locale={{ emptyText: <Empty description={t("playwright.testdata.noPyunitScript")} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
              />
            </div>
          </Card>
        </Col>

      </Row>

      {/* 导入 Playwright 脚本弹窗 */}
      <Modal
        title={t('playwright.testdata.importPlaywrightScript')}
        open={importModalVisible}
        onCancel={() => setImportModalVisible(false)}
        width={500}
        footer={null}
      >
        <Space direction='vertical' style={{ width: '100%' }} size='middle'>
          <div style={{ background: '#fafafa', padding: 16, borderRadius: 8, textAlign: 'center' }}>
            <Upload
              accept='.jmx'
              multiple
              showUploadList={true}
              customRequest={async ({ file, onSuccess, onError }) => {
                try {
                  const formData = new FormData()
                  formData.append('file', file)
                  await scriptApi.import(formData)
                  message.success(t('playwright.testdata.importSuccess', { name: file.name }))
                  onSuccess()
                } catch (error) {
                  message.error(t('playwright.testdata.importFailed', { name: file.name, error: error.message }))
                  onError(error)
                }
              }}
              onChange={({ fileList }) => {
                if (fileList.every(f => f.status === 'done' || f.status === 'error')) {
                  const allDone = fileList.every(f => f.status === 'done')
                  if (allDone) {
                    setImportModalVisible(false)
                    fetchScripts(scriptSearch)
                  }
                }
              }}
            >
              <Button icon={<UploadOutlined />} size='large' style={{ borderRadius: 8, height: 80, width: 200, fontSize: 16 }}>
                {t('playwright.testdata.selectJmxHint')}
              </Button>
            </Upload>
          </div>
          <div style={{ fontSize: 12, color: '#999', textAlign: 'center' }}>
            {t('playwright.testdata.jmxSupportHint')}
          </div>
        </Space>
      </Modal>

      {/* 导入单元测试代码弹窗 */}
      <Modal
        title={t('playwright.testdata.importPyunitCode')}
        open={PyunitImportModalVisible}
        onCancel={() => setPyunitImportModalVisible(false)}
        width={500}
        footer={null}
      >
        <Space direction='vertical' style={{ width: '100%' }} size='middle'>
          <div style={{ background: '#fafafa', padding: 16, borderRadius: 8, textAlign: 'center' }}>
            <Upload
              accept='.py'
              multiple
              showUploadList={true}
              customRequest={async ({ file, onSuccess, onError }) => {
                try {
                  const formData = new FormData()
                  formData.append('file', file)
                  await PyunitApi.import(formData)
                  message.success(t('playwright.testdata.importSuccess', { name: file.name }))
                  onSuccess()
                } catch (error) {
                  message.error(t('playwright.testdata.importFailed', { name: file.name, error: error.message }))
                  onError(error)
                }
              }}
              onChange={({ fileList }) => {
                if (fileList.every(f => f.status === 'done' || f.status === 'error')) {
                  const allDone = fileList.every(f => f.status === 'done')
                  if (allDone) {
                    setPyunitImportModalVisible(false)
                    fetchPyunitScripts(PyunitSearch)
                  }
                }
              }}
            >
              <Button icon={<UploadOutlined />} size='large' style={{ borderRadius: 8, height: 80, width: 200, fontSize: 16 }}>
                {t('playwright.testdata.selectPyHint')}
              </Button>
            </Upload>
          </div>
          <div style={{ fontSize: 12, color: '#999', textAlign: 'center' }}>
            {t('playwright.testdata.pySupportHint')}
          </div>
        </Space>
      </Modal>
      {/* 单元测试代码内容查看 */}
      <Modal
        title={t('playwright.testdata.viewPyunitCode')}
        open={PyunitScriptViewVisible}
        onCancel={() => setPyunitScriptViewVisible(false)}
        width={700}
        footer={[
          <Button key='close' onClick={() => setPyunitScriptViewVisible(false)}>{t('playwright.testdata.close')}</Button>
        ]}
      >
        <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 4, maxHeight: 400, overflow: 'auto', whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: 12 }}>
          {PyunitScriptViewContent}
        </pre>
      </Modal>
      {/* 脚本内容查看 */}
      <Modal
        title={t('playwright.testdata.viewScript')}
        open={scriptViewVisible}
        onCancel={() => setScriptViewVisible(false)}
        width={700}
        footer={[
          <Button key="close" onClick={() => setScriptViewVisible(false)}>{t('playwright.testdata.close')}</Button>
        ]}
      >
        <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 4, maxHeight: 400, overflow: 'auto', whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: 12 }}>
          {scriptViewContent}
        </pre>
      </Modal>
    </div>
  )
}

export default TestData
