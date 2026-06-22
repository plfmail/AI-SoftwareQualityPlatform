import React, { useState, useEffect } from 'react'
import {
  Row, Col, Card, Table, Button, Input, Upload, message, Space,
  Modal, Tag, Typography, Empty, Popconfirm, Tooltip, Divider
} from 'antd'
import {
  DatabaseOutlined, UploadOutlined, EyeOutlined,
  DeleteOutlined, DownloadOutlined, RobotOutlined,
  CodeOutlined, RocketOutlined, RadarChartOutlined,
  ReloadOutlined, SearchOutlined, SettingOutlined,
  FileTextOutlined
} from '@ant-design/icons'
import { dataApi, scriptApi, nmapApi } from '../services/api'
import { useTranslation } from 'react-i18next'
import dayjs from 'dayjs'

const { TextArea } = Input
const { Text } = Typography

function TestData() {
  const { t } = useTranslation()
  // ===== 测试数据状态 =====
  const [dataFiles, setDataFiles] = useState([])
  const [loading, setLoading] = useState(false)
  const [generateModalVisible, setGenerateModalVisible] = useState(false)
  const [previewModalVisible, setPreviewModalVisible] = useState(false)
  const [previewData, setPreviewData] = useState(null)
  const [requirement, setRequirement] = useState('')
  const [generating, setGenerating] = useState(false)

  // ===== 脚本库状态 =====
  const [scripts, setScripts] = useState([])
  const [nmapScripts, setNmapScripts] = useState([])
  const [scriptLoading, setScriptLoading] = useState(false)
  const [nmapLoading, setNmapLoading] = useState(false)
  const [scriptSearch, setScriptSearch] = useState('')
  const [nmapSearch, setNmapSearch] = useState('')
  const [scriptViewVisible, setScriptViewVisible] = useState(false)
  const [scriptViewContent, setScriptViewContent] = useState('')
  const [importModalVisible, setImportModalVisible] = useState(false)
  const [nmapImportModalVisible, setNmapImportModalVisible] = useState(false)
  const [nmapScriptViewVisible, setNmapScriptViewVisible] = useState(false)
  const [nmapScriptViewContent, setNmapScriptViewContent] = useState('')
  const [selectedScriptKeys, setSelectedScriptKeys] = useState([])
  const [selectedNmapKeys, setSelectedNmapKeys] = useState([])

  useEffect(() => {
    fetchDataFiles()
    fetchScripts()
    fetchNmapScripts()
  }, [])

  // ===== 测试数据 API =====
  const fetchDataFiles = async () => {
    setLoading(true)
    try {
      const res = await dataApi.list()
      if (res.success) setDataFiles(res.files)
    } catch (error) {
      message.error(t('testdata.fetchDataFailed'))
    } finally {
      setLoading(false)
    }
  }

  const handleGenerate = async () => {
    if (!requirement.trim()) {
      message.warning(t('testdata.enterGenRequirement'))
      return
    }
    setGenerating(true)
    try {
      const res = await dataApi.generate({
        requirement,
        name: `data_${dayjs().format('YYYYMMDD_HHmmss')}`
      })
      if (res.success) {
        message.success(t('testdata.genDataSuccess', { count: res.total_rows }))
        setGenerateModalVisible(false)
        setRequirement('')
        fetchDataFiles()
      }
    } catch (error) {
      message.error(t('testdata.genFailed', { msg: error.message }))
    } finally {
      setGenerating(false)
    }
  }

  const handlePreview = async (record) => {
    try {
      const dataId = record.name.split('_').pop().replace(/\.(csv|txt|tsv|json)$/, '')
      const res = await dataApi.preview(dataId)
      if (res.success) {
        setPreviewData(res)
        setPreviewModalVisible(true)
      }
    } catch (error) {
      message.error(t('testdata.previewFailed'))
    }
  }

  const handleUpload = async (info) => {
    if (info.file.status === 'done') {
      message.success(t('testdata.uploadSuccess'))
      fetchDataFiles()
    }
  }

  // ===== 脚本库 API =====
  const fetchScripts = async (keyword = '') => {
    setScriptLoading(true)
    try {
      const res = await scriptApi.list(keyword)
      if (res.success) setScripts(res.scripts || [])
    } catch (e) {
      console.error('获取脚本列表失败', e)
    } finally {
      setScriptLoading(false)
    }
  }

  const fetchNmapScripts = async (keyword = '') => {
    setNmapLoading(true)
    try {
      const res = await nmapApi.list(keyword)
      if (res.success) setNmapScripts(res.scripts || [])
    } catch (e) {
      console.error('获取 Nmap 脚本失败', e)
    } finally {
      setNmapLoading(false)
    }
  }
  const handleNmapViewScript = async (record) => {
    try {
      const res = await nmapApi.get(record.scan_id)
      if (res.success) {
        setNmapScriptViewContent(res.script?.content || res.content || t('testdata.cannotReadContent'))
        setNmapScriptViewVisible(true)
      }
    } catch (e) {
      message.error(t('testdata.loadScriptFailed'))
    }
  }

  const [editingScriptId, setEditingScriptId] = useState(null)
  const [editingDescription, setEditingDescription] = useState('')

  const handleViewScript = async (record) => {
    try {
      const res = await scriptApi.get(record.script_id || record.name)
      if (res.success) {
        setScriptViewContent(res.content || res.script?.content || t('testdata.cannotReadContent'))
        setEditingDescription(record.description || '')
        setEditingScriptId(record.script_id || record.name)
        setScriptViewVisible(true)
      }
    } catch (e) {
      message.error(t('testdata.loadScriptFailed'))
    }
  }

  const handleSaveScript = async () => {
    if (!editingScriptId) return
    try {
      const res = await scriptApi.update(editingScriptId, { content: scriptViewContent, description: editingDescription })
      if (res.success) {
        message.success(t('testdata.scriptUpdated'))
        setScriptViewVisible(false)
        fetchScripts(scriptSearch)
      } else {
        message.error(res.error || t('testdata.saveFailed'))
      }
    } catch (e) {
      message.error(t('testdata.saveFailedMsg', { msg: e.message }))
    }
  }

  const handleDeleteScript = async (record) => {
    try {
      await scriptApi.delete(record.script_id || record.name)
      message.success(t('testdata.scriptDeleted'))
      fetchScripts(scriptSearch)
    } catch (e) {
      message.error(t('testdata.deleteFailedMsg', { msg: e.message }))
    }
  }

  const handleBatchDeleteScripts = async () => {
    if (selectedScriptKeys.length === 0) {
      message.warning(t('testdata.pleaseSelectScriptsToDelete'))
      return
    }
    try {
      for (const key of selectedScriptKeys) {
        await scriptApi.delete(key)
      }
      message.success(t('testdata.batchDeleteSuccess', { count: selectedScriptKeys.length }))
      setSelectedScriptKeys([])
      fetchScripts(scriptSearch)
    } catch (e) {
      message.error(t('testdata.batchDeleteFailed', { msg: e.message }))
    }
  }

  const handleBatchDeleteNmap = async () => {
    if (selectedNmapKeys.length === 0) {
      message.warning(t('testdata.pleaseSelectScriptsToDelete'))
      return
    }
    try {
      for (const key of selectedNmapKeys) {
        await nmapApi.delete(key)
      }
      message.success(t('testdata.batchDeleteSuccess', { count: selectedNmapKeys.length }))
      setSelectedNmapKeys([])
      fetchNmapScripts(nmapSearch)
    } catch (e) {
      message.error(t('testdata.batchDeleteFailed', { msg: e.message }))
    }
  }

  const handleExportScripts = () => {
    if (selectedScriptKeys.length === 0) {
      message.warning(t('testdata.pleaseSelectScriptsToExport'))
      return
    }
    selectedScriptKeys.forEach(id => {
      window.open(scriptApi.export(id), '_blank')
    })
    message.success(t('testdata.exportingScripts', { count: selectedScriptKeys.length }))
  }

  const handleExportNames = () => {
    if (selectedScriptKeys.length === 0) {
      message.warning(t('testdata.pleaseSelectScriptsToExport'))
      return
    }
    const names = scripts
      .filter(s => selectedScriptKeys.includes(s.script_id))
      .map(s => s.name.replace(/_[a-f0-9-]{36}\.jmx$/, '').replace('.jmx', ''))
      .filter(Boolean)
    const blob = new Blob([names.join('\n')], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `jmeter_script_names_${dayjs().format('YYYYMMDD_HHmmss')}.txt`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    message.success(t('testdata.exported', { count: names.length }))
  }

  const handleExportNmap = async () => {
    if (selectedNmapKeys.length === 0) {
      message.warning(t('testdata.pleaseSelectScriptsToExport'))
      return
    }
    for (const id of selectedNmapKeys) {
      try {
        const res = await nmapApi.get(id)
        if (res.success) {
          const blob = new Blob([res.content || ''], { type: 'text/plain;charset=utf-8' })
          const url = URL.createObjectURL(blob)
          const a = document.createElement('a')
          a.href = url
          a.download = res.name || `nmap_${id}.nse`
          document.body.appendChild(a)
          a.click()
          document.body.removeChild(a)
          URL.revokeObjectURL(url)
          await new Promise(r => setTimeout(r, 300))
        }
      } catch (e) {
        message.error(t('testdata.exportFailed', { id: id, msg: e.message }))
      }
    }
    message.success(t('testdata.exportedScripts', { count: selectedNmapKeys.length }))
  }

  const handleExportNmapNames = () => {
    if (selectedNmapKeys.length === 0) {
      message.warning(t('testdata.pleaseSelectScriptsToExport'))
      return
    }
    const names = nmapScripts
      .filter(s => selectedNmapKeys.includes(s.scan_id))
      .map(s => s.name)
      .filter(Boolean)
    const blob = new Blob([names.join('\n')], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `nmap_script_names_${dayjs().format('YYYYMMDD_HHmmss')}.txt`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    message.success(t('testdata.exported', { count: names.length }))
  }

  // ===== 列定义 =====
  const dataColumns = [
    {
      title: t('testdata.fileName'),
      dataIndex: 'name',
      key: 'name',
      render: (text) => (
        <Space>
          <DatabaseOutlined style={{ color: '#52c41a' }} />
          <span>{text}</span>
        </Space>
      )
    },
    {
      title: t('testdata.size'),
      dataIndex: 'size',
      key: 'size',
      width: 100,
      render: (size) => `${(size / 1024).toFixed(1)} KB`
    },
    {
      title: t('testdata.modifyTime'),
      dataIndex: 'modified',
      key: 'modified',
      width: 180,
      render: (time) => dayjs(time).format('YYYY-MM-DD HH:mm')
    },
    {
      title: t('testdata.action'),
      key: 'action',
      width: 200,
      render: (_, record) => (
        <Space>
          <Button icon={<EyeOutlined />} size="small" onClick={() => handlePreview(record)}>{t('testdata.preview')}</Button>
          <Button icon={<DownloadOutlined />} size="small" href={record.path} download>{t('testdata.download')}</Button>
          <Popconfirm title={t('testdata.confirmDelete')} onConfirm={async () => {
            try {
              await dataApi.delete(record.name)
              message.success(t('testdata.deleted'))
              fetchDataFiles()
            } catch (err) {
              message.error(t('testdata.deleteFailed'))
            }
          }}>
            <Button icon={<DeleteOutlined />} size="small" danger />
          </Popconfirm>
        </Space>
      )
    }
  ]

  const scriptColumns = [
    {
      title: t('testdata.scriptName'),
      dataIndex: 'name',
      key: 'name',
      width: 200,
      ellipsis: true,
      render: (text) => (
        <Tooltip title={text}>
          <span style={{ fontWeight: 500 }}>{text.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx')}</span>
        </Tooltip>
      )
    },
    {
      title: t('testdata.description'),
      dataIndex: 'description',
      key: 'description',
      width: 400,
      render: (text) => <div style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{text || '-'}</div>
    },
    {
      title: t('testdata.time'),
      dataIndex: 'modified',
      key: 'modified',
      width: 130,
      align: 'center',
      render: (t) => <span style={{ color: '#666' }}>{t ? dayjs(t).format('MM-DD HH:mm') : '-'}</span>
    },
    {
      title: t('testdata.userName'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 90,
      align: 'center',
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    },
    {
      title: t('testdata.status'),
      dataIndex: 'status',
      key: 'status',
      width: 70,
      align: 'center',
      render: (s) => {
        const colors = { generated: 'blue', completed: 'success', running: 'processing', failed: 'error', stalled: 'warning', active: 'blue' }
        const labels = { generated: t('testdata.statusGenerated'), completed: t('testdata.statusCompleted'), running: t('testdata.statusRunning'), failed: t('testdata.statusFailed'), stalled: t('testdata.statusStalled'), active: t('testdata.statusGenerated') }
        return <Tag color={colors[s] || 'default'} style={{ fontSize: 12, margin: 0 }}>{labels[s] || s || '-'}</Tag>
      }
    },
    {
      title: t('testdata.action'),
      key: 'action',
      width: 80,
      align: 'center',
      render: (_, record) => (
        <Button size="small" type="link" onClick={() => handleViewScript(record)}>{t('testdata.view')}</Button>
      )
    },
  ]

  const nmapColumns = [
    {
      title: t('testdata.scriptName'),
      dataIndex: 'name',
      key: 'name',
      width: 200,
      ellipsis: true,
      render: (text) => <span style={{ fontWeight: 500 }}>{text}</span>
    },
    {
      title: t('testdata.description'),
      dataIndex: 'description',
      key: 'description',
      width: 400,
      render: (text) => <div style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{text || '-'}</div>
    },
    {
      title: t('testdata.time'),
      dataIndex: 'modified',
      key: 'modified',
      width: 130,
      align: 'center',
      render: (t) => <span style={{ color: '#666' }}>{t ? dayjs(t).format('MM-DD HH:mm') : '-'}</span>
    },
    {
      title: t('testdata.userName'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 90,
      align: 'center',
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    },
    {
      title: t('testdata.status'),
      dataIndex: 'status',
      key: 'status',
      width: 70,
      align: 'center',
      render: (s) => {
        const colors = { generated: 'blue', completed: 'success', running: 'processing', failed: 'error', stalled: 'warning', active: 'blue' }
        const labels = { generated: t('testdata.statusGenerated'), completed: t('testdata.statusCompleted'), running: t('testdata.statusRunning'), failed: t('testdata.statusFailed'), stalled: t('testdata.statusStalled'), active: t('testdata.statusGenerated') }
        return <Tag color={colors[s] || 'default'} style={{ fontSize: 12, margin: 0 }}>{labels[s] || s || '-'}</Tag>
      }
    },
    {
      title: t('testdata.action'),
      key: 'action',
      width: 80,
      align: 'center',
      render: (_, record) => (
        <Button size="small" type="link" onClick={() => handleNmapViewScript(record)}>{t('testdata.view')}</Button>
      )
    }
  ]

  return (
    <div className="fade-in">
      <Row gutter={[16, 16]} align="stretch">
        {/* 左侧：JMeter脚本库 */}
        <Col xs={24} lg={17} style={{ display: 'flex' }}>
          <Card
            title={
              <Space>
                <CodeOutlined style={{ color: '#1890ff', fontSize: 18 }} />
                <span style={{ fontWeight: 600 }}>{t('testdata.jmeterScriptLib')}</span>
                <Tag color="blue">{scripts.length + nmapScripts.length}</Tag>
              </Space>
            }
            bordered={false}
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', flex: 1, display: 'flex', flexDirection: 'column' }}
            bodyStyle={{ flex: 1, display: 'flex', flexDirection: 'column' }}
          >
            {/* JMeter 脚本 */}
            <div style={{ marginBottom: 16 }}>
              <Space style={{ width: '100%', justifyContent: 'space-between', marginBottom: 8 }}>
                <Space>
                  <RocketOutlined style={{ color: '#faad14' }} />
                  <Text strong>{t('testdata.jmeterScripts')}</Text>
                  <Tag color="blue">{scripts.length}</Tag>
                </Space>
                <Space>
                  {selectedScriptKeys.length > 0 && (
                    <Popconfirm title={t('testdata.confirmDeleteSelected', { count: selectedScriptKeys.length })} onConfirm={handleBatchDeleteScripts}>
                      <Button size="small" danger icon={<DeleteOutlined />}>{t('testdata.deleteSelected', { count: selectedScriptKeys.length })}</Button>
                    </Popconfirm>
                  )}
                  {selectedScriptKeys.length > 0 && (
                    <><Button size="small" icon={<DownloadOutlined />} onClick={handleExportScripts}>{t('testdata.exportSelected', { count: selectedScriptKeys.length })}</Button>
                    <Button size="small" icon={<FileTextOutlined />} onClick={handleExportNames}>导出名称</Button></>
                  )}
                  <Button icon={<UploadOutlined />} size="small" onClick={() => setImportModalVisible(true)}>{t('testdata.import')}</Button>
                  <Button icon={<ReloadOutlined />} size="small" onClick={() => fetchScripts(scriptSearch)} />
                </Space>
              </Space>
              <Input
                prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
                placeholder={t('testdata.searchScripts')}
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
                locale={{ emptyText: <Empty description={t('testdata.noJmeterScripts')} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
              />
            </div>

            <Divider style={{ margin: '12px 0' }} />

            {/* Nmap 脚本 */}
            <div>
              <Space style={{ width: '100%', justifyContent: 'space-between', marginBottom: 8 }}>
                <Space>
                  <RadarChartOutlined style={{ color: '#52c41a' }} />
                  <Text strong>{t('testdata.nmapScripts')}</Text>
                  <Tag color="green">{nmapScripts.length}</Tag>
                </Space>
                <Space>
                  {selectedNmapKeys.length > 0 && (
                    <Popconfirm title={t('testdata.confirmDeleteSelected', { count: selectedNmapKeys.length })} onConfirm={handleBatchDeleteNmap}>
                      <Button size="small" danger icon={<DeleteOutlined />}>{t('testdata.deleteSelected', { count: selectedNmapKeys.length })}</Button>
                    </Popconfirm>
                  )}
                  {selectedNmapKeys.length > 0 && (
                    <><Button size="small" icon={<DownloadOutlined />} onClick={handleExportNmap}>{t('testdata.exportSelected', { count: selectedNmapKeys.length })}</Button>
                    <Button size="small" icon={<FileTextOutlined />} onClick={handleExportNmapNames}>导出名称</Button></>
                  )}
                  <Button icon={<UploadOutlined />} size="small" onClick={() => setNmapImportModalVisible(true)}>{t('testdata.import')}</Button>
                  <Button icon={<ReloadOutlined />} size="small" onClick={() => fetchNmapScripts(nmapSearch)} />
                </Space>
              </Space>
              <Input
                prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
                placeholder={t('testdata.searchScripts')}
                size="small"
                value={nmapSearch}
                onChange={(e) => { setNmapSearch(e.target.value); fetchNmapScripts(e.target.value) }}
                style={{ marginBottom: 8 }}
              />
              <Table
                dataSource={nmapScripts}
                columns={nmapColumns}
                rowKey="scan_id"
                rowSelection={{
                  selectedRowKeys: selectedNmapKeys,
                  onChange: (keys) => setSelectedNmapKeys(keys),
                }}
                size="small"
                loading={nmapLoading}
                pagination={{ pageSize: 5, size: 'small', showSizeChanger: false }}
                locale={{ emptyText: <Empty description={t('testdata.noNmapScripts')} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
              />
            </div>
          </Card>
        </Col>

        {/* 右侧：参数化设置 */}
        <Col xs={24} lg={7} style={{ display: 'flex' }}>
          <Card
            title={
              <Space>
                <SettingOutlined style={{ color: '#52c41a', fontSize: 18 }} />
                <span style={{ fontWeight: 600 }}>{t('testdata.paramSettings')}</span>
              </Space>
            }
            extra={
              <Space>
                <Upload
                  accept=".csv,.txt,.tsv,.json"
                  showUploadList={false}
                  customRequest={async ({ file, onSuccess }) => {
                    try {
                      await dataApi.upload(file)
                      onSuccess()
                      fetchDataFiles()
                    } catch (error) {
                      message.error(t('testdata.uploadFailed'))
                    }
                  }}
                >
                  <Button icon={<UploadOutlined />}>{t('testdata.uploadCsv')}</Button>
                </Upload>
                <Button type="primary" icon={<RobotOutlined />} onClick={() => setGenerateModalVisible(true)}>
                  {t('testdata.aiGenData')}
                </Button>
              </Space>
            }
            bordered={false}
            style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', flex: 1, display: 'flex', flexDirection: 'column' }}
            bodyStyle={{ flex: 1, display: 'flex', flexDirection: 'column' }}
          >
            <Table
              dataSource={dataFiles}
              columns={dataColumns}
              rowKey="name"
              loading={loading}
              pagination={{ pageSize: 5, size: 'small' }}
              locale={{ emptyText: <Empty description={t('testdata.noDataFiles')} /> }}
              size="small"
              style={{ flex: 1 }}
            />
          </Card>
        </Col>
      </Row>

      {/* 生成数据模态框 */}
      <Modal
        title={t('testdata.aiGenDataTitle')}
        open={generateModalVisible}
        onOk={handleGenerate}
        onCancel={() => setGenerateModalVisible(false)}
        confirmLoading={generating}
        okText={t('testdata.generate')}
        cancelText={t('testdata.cancel')}
        width={600}
      >
        <Space direction="vertical" style={{ width: '100%' }} size="large">
          <Text>{t('testdata.genDataDesc')}</Text>
          <TextArea
            rows={4}
            placeholder={t('testdata.genDataPlaceholder')}
            value={requirement}
            onChange={(e) => setRequirement(e.target.value)}
          />
        </Space>
      </Modal>

      {/* 预览模态框 */}
      <Modal
        title={t('testdata.dataPreviewTitle')}
        open={previewModalVisible}
        onCancel={() => setPreviewModalVisible(false)}
        width={800}
        footer={[
          <Button key="close" onClick={() => setPreviewModalVisible(false)}>{t('testdata.close')}</Button>
        ]}
      >
        {previewData && (
          <div>
            <p>{t('testdata.totalDataRows', { count: previewData.total_rows })}</p>
            <Table
              dataSource={previewData.data.map((row, i) => {
                const obj = {}
                previewData.headers.forEach((h, j) => obj[h] = row[j])
                obj.key = i
                return obj
              })}
              columns={previewData.headers.map(h => ({ title: h, dataIndex: h, key: h }))}
              size="small"
              pagination={{ pageSize: 10 }}
              scroll={{ x: 'max-content' }}
            />
          </div>
        )}
      </Modal>


      {/* 导入脚本弹窗 */}
      <Modal
        title={t('testdata.importJmeterScript')}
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
                  message.success(t('testdata.importSuccess', { name: file.name }))
                  onSuccess()
                } catch (error) {
                  message.error(t('testdata.importFailed', { name: file.name, msg: error.message }))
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
                {t('testdata.selectJmxFiles')}
              </Button>
            </Upload>
          </div>
          <div style={{ fontSize: 12, color: '#999', textAlign: 'center' }}>
            {t('testdata.jmxSupportTip')}
          </div>
        </Space>
      </Modal>

      {/* Nmap 导入脚本弹窗 */}
      <Modal
        title={t('testdata.importNmapScript')}
        open={nmapImportModalVisible}
        onCancel={() => setNmapImportModalVisible(false)}
        width={500}
        footer={null}
      >
        <Space direction='vertical' style={{ width: '100%' }} size='middle'>
          <div style={{ background: '#fafafa', padding: 16, borderRadius: 8, textAlign: 'center' }}>
            <Upload
              accept='.nse,.lua'
              multiple
              showUploadList={true}
              customRequest={async ({ file, onSuccess, onError }) => {
                try {
                  const formData = new FormData()
                  formData.append('file', file)
                  await nmapApi.import(formData)
                  message.success(t('testdata.importSuccess', { name: file.name }))
                  onSuccess()
                } catch (error) {
                  message.error(t('testdata.importFailed', { name: file.name, msg: error.message }))
                  onError(error)
                }
              }}
              onChange={({ fileList }) => {
                if (fileList.every(f => f.status === 'done' || f.status === 'error')) {
                  const allDone = fileList.every(f => f.status === 'done')
                  if (allDone) {
                    setNmapImportModalVisible(false)
                    fetchNmapScripts(nmapSearch)
                  }
                }
              }}
            >
              <Button icon={<UploadOutlined />} size='large' style={{ borderRadius: 8, height: 80, width: 200, fontSize: 16 }}>
                {t('testdata.selectNseFiles')}
              </Button>
            </Upload>
          </div>
          <div style={{ fontSize: 12, color: '#999', textAlign: 'center' }}>
            {t('testdata.nseSupportTip')}
          </div>
        </Space>
      </Modal>
      {/* Nmap 脚本内容查看 */}
      <Modal
        title={t('testdata.viewNmapScript')}
        open={nmapScriptViewVisible}
        onCancel={() => setNmapScriptViewVisible(false)}
        width={700}
        footer={[
          <Button key='close' onClick={() => setNmapScriptViewVisible(false)}>{t('testdata.close')}</Button>
        ]}
      >
        <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 4, maxHeight: 400, overflow: 'auto', whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: 12 }}>
          {nmapScriptViewContent}
        </pre>
      </Modal>
      {/* 脚本内容查看 */}
      <Modal
        title={t('testdata.viewScript')}
        open={scriptViewVisible}
        onCancel={() => setScriptViewVisible(false)}
        width={700}
        footer={[<Button key="close" onClick={() => setScriptViewVisible(false)}>{t('testdata.close')}</Button>]}
      >
        <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 4, maxHeight: 400, overflow: 'auto', whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: 12 }}>
          {scriptViewContent}
        </pre>
      </Modal>
    </div>
  )
}

export default TestData
