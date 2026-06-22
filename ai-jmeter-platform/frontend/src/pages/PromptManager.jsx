import React, { useState, useEffect } from 'react'
import {
  Card, Table, Button, Modal, Form, Input, Select, Space,
  message, Tag, Typography, Upload, Divider, Steps, Alert, Spin, Popconfirm, Row, Col
} from 'antd'
import {
  PlusOutlined, ExportOutlined, ImportOutlined, ReloadOutlined, EyeOutlined,
  RobotOutlined, UploadOutlined, EditOutlined, DeleteOutlined, SettingOutlined
} from '@ant-design/icons'
import { promptApi } from '../services/api'
import { useTranslation } from 'react-i18next'

const { TextArea } = Input
const { Text } = Typography

function PromptManager() {
  const { t } = useTranslation()
  const [templates, setTemplates] = useState([])
  const [categories, setCategories] = useState([])
  const [categoryMap, setCategoryMap] = useState({})
  const [loading, setLoading] = useState(false)
  const [modalVisible, setModalVisible] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [viewContent, setViewContent] = useState(null)
  const [form] = Form.useForm()

  const [genRequirement, setGenRequirement] = useState('')
  const [genName, setGenName] = useState('')
  const [genCategory, setGenCategory] = useState('custom')
  const [genLoading, setGenLoading] = useState(false)
  const [genResult, setGenResult] = useState(null)
  const [selectedRowKeys, setSelectedRowKeys] = useState([])
  const [filterCategory, setFilterCategory] = useState('')
  const [filterUser, setFilterUser] = useState('')

  // 分类管理弹窗
  const [catModalVisible, setCatModalVisible] = useState(false)
  const [catForm] = Form.useForm()
  const [catEditingCode, setCatEditingCode] = useState(null)

  useEffect(() => { fetchAll() }, [])

  const fetchAll = async () => {
    await fetchCategories()
    await fetchList()
  }

  const fetchCategories = async () => {
    try {
      const res = await promptApi.listCategories()
      if (res.success) {
        const cats = res.categories || []
        setCategories(cats)
        const map = {}
        cats.forEach(c => { map[c.code] = c })
        setCategoryMap(map)
        // 如果当前选中的分类已不存在，重置为 custom
        if (!map[genCategory]) setGenCategory('custom')
      }
    } catch (e) {
      console.error('获取分类失败', e)
    }
  }

  const fetchList = async () => {
    setLoading(true)
    try {
      const res = await promptApi.list()
      if (res.success) setTemplates(res.templates || [])
    } catch (e) {
      message.error(t('promptmanager.fetchListFailed'))
    } finally {
      setLoading(false)
    }
  }

  const handleCreate = () => {
    setEditingId(null)
    form.resetFields()
    setModalVisible(true)
  }

  const handleEdit = (record) => {
    setEditingId(record.id)
    form.setFieldsValue(record)
    setModalVisible(true)
  }

  const handleDelete = async (id) => {
    try {
      await promptApi.delete(id)
      message.success(t('promptmanager.deleted'))
      fetchList()
    } catch (e) {
      message.error(t('promptmanager.deleteFailed') + ': ' + e.message)
    }
  }

  const handleBatchDelete = async () => {
    if (selectedRowKeys.length === 0) return
    try {
      for (const id of selectedRowKeys) {
        await promptApi.delete(id)
      }
      message.success(`已${t('promptmanager.delete')} ${selectedRowKeys.length} 个模板`)
      setSelectedRowKeys([])
      fetchList()
    } catch (e) {
      message.error(t('promptmanager.batchDeleteFailed') + ': ' + e.message)
    }
  }

  const handleSave = async () => {
    try {
      const values = await form.validateFields()
      if (editingId) {
        await promptApi.update(editingId, values)
        message.success(t('promptmanager.updated'))
      } else {
        await promptApi.create(values)
        message.success(t('promptmanager.created'))
      }
      setModalVisible(false)
      fetchList()
    } catch (e) {
      if (e.errorFields) return
      message.error(t('promptmanager.saveFailed', { msg: e.message }))
    }
  }

  const handleGenerate = async () => {
    if (!genRequirement.trim()) {
      message.warning(t('promptmanager.enterPromptRequirement'))
      return
    }
    setGenLoading(true)
    setGenResult(null)
    try {
      const res = await promptApi.generate({ requirement: genRequirement, category: genCategory })
      if (res.success) {
        setGenResult(res.content)
        message.success(t('promptmanager.promptGenerated'))
      } else {
        message.error(res.error || t('promptmanager.genFailed'))
      }
    } catch (e) {
      message.error(t('promptmanager.genFailedMsg', { msg: e.message }))
    } finally {
      setGenLoading(false)
    }
  }

  const handleSaveGenerated = () => {
    form.setFieldsValue({ name: genName, category: genCategory, content: genResult })
    setModalVisible(true)
  }

  const handleExport = async () => {
    try {
      const res = await promptApi.export()
      if (res.success) {
        const blob = new Blob([JSON.stringify(res, null, 2)], { type: 'application/json' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = 'prompt_templates.json'
        a.click()
        URL.revokeObjectURL(url)
        message.success(t('promptmanager.exportSuccess'))
      }
    } catch (e) {
      message.error(t('promptmanager.exportFailed'))
    }
  }

  const handleImport = async (file) => {
    const reader = new FileReader()
    reader.onload = async (e) => {
      try {
        const data = JSON.parse(e.target.result)
        const res = await promptApi.import({ templates: data.templates })
        if (res.success) {
          message.success(t('promptmanager.importedTemplates', { count: res.imported }))
          fetchList()
        } else {
          message.error(res.error || t('promptmanager.importFailed'))
        }
      } catch (ex) {
        message.error(t('promptmanager.jsonFormatError'))
      }
    }
    reader.readAsText(file)
    return false
  }

  // ===== 分类管理 =====
  const handleSaveCategory = async () => {
    try {
      const values = await catForm.validateFields()
      if (catEditingCode) {
        await promptApi.updateCategory(catEditingCode, values)
        message.success(t('promptmanager.categoryUpdated'))
      } else {
        await promptApi.createCategory(values)
        message.success(t('promptmanager.categoryCreated'))
      }
      setCatModalVisible(false)
      fetchCategories()
    } catch (e) {
      if (e.errorFields) return
      message.error(t('promptmanager.saveFailedUnknown', { msg: e.message || e.error || t('promptmanager.unknownError') }))
    }
  }

  const handleDeleteCategory = async (code) => {
    try {
      const res = await promptApi.deleteCategory(code)
      if (res.success) {
        message.success(t('promptmanager.categoryDeleted'))
        fetchCategories()
      } else {
        message.error(res.error || t('promptmanager.deleteFailed'))
      }
    } catch (e) {
      message.error(t('promptmanager.deleteFailed') + ': ' + e.message)
    }
  }

  const categoryOptions = categories.map(c => ({ value: c.code, label: c.label }))

  const filteredTemplates = templates.filter(t => {
    if (filterCategory && t.category !== filterCategory) return false
    if (filterUser && (t.created_by_name || '-') !== filterUser) return false
    return true
  })

  const userOptions = [...new Set(templates.filter(t => t.created_by_name && t.created_by_name !== '-').map(t => t.created_by_name))]

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 50 },
    { title: t('promptmanager.templateName'), dataIndex: 'name', width: 250, ellipsis: true },
    { title: t('promptmanager.colDescription'), dataIndex: 'description', width: 400 },
    {
      title: t('promptmanager.colCategory'), dataIndex: 'category', width: 110,
      render: (c) => {
        const cfg = categoryMap[c] || { label: c, color: 'default' }
        return <Tag color={cfg.color}>{cfg.label}</Tag>
      }
    },
    {
      title: t('promptmanager.colCreatedBy'), dataIndex: 'created_by_name', width: 90,
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    },
    {
      title: t('promptmanager.colFixes'), dataIndex: 'fixes', width: 60, align: 'center',
      render: (f) => {
        if (!f) return '-'
        try {
          const arr = JSON.parse(f)
          if (!arr || arr.length === 0) return '-'
          return <Tooltip title={arr.map((s, i) => `${i+1}. ${s}`).join('\n')}><Tag color="orange">{arr.length}</Tag></Tooltip>
        } catch { return '-' }
      }
    },
    {
      title: t('promptmanager.action'), key: 'action', width: 100,
      render: (_, record) => (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <Space size={4}>
            <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => setViewContent(record)} style={{ padding: 0 }}>{t('promptmanager.view')}</Button>
            <Button type="link" size="small" icon={<EditOutlined />} onClick={() => handleEdit(record)} style={{ padding: 0 }}>{t('promptmanager.edit')}</Button>
          </Space>
          <Popconfirm title={t('promptmanager.confirmDelete')} onConfirm={() => handleDelete(record.id)}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />} style={{ padding: 0, width: 'fit-content' }}>{t('promptmanager.delete')}</Button>
          </Popconfirm>
        </div>
      )
    },
  ]

  const catColumns = [
    { title: t('promptmanager.colCode'), dataIndex: 'code', width: 150 },
    { title: t('promptmanager.colDisplayName'), dataIndex: 'label', width: 150 },
    { title: t('promptmanager.colColor'), dataIndex: 'color', width: 100, render: c => <Tag color={c}>{c}</Tag> },
    { title: t('promptmanager.type'), dataIndex: 'system', width: 100, render: s => s ? <Tag color="blue">系统</Tag> : <Tag>自定义</Tag> },
    {
      title: t('promptmanager.action'), key: 'action', width: 120,
      render: (_, record) => (
        <Space size={4}>
          {!record.system && (
            <>
              <Button type="link" size="small" icon={<EditOutlined />} onClick={() => { setCatEditingCode(record.code); catForm.setFieldsValue(record); setCatModalVisible(true); }} style={{ padding: 0 }}>{t('promptmanager.edit')}</Button>
              <Popconfirm title={t('promptmanager.confirmDelete')} onConfirm={() => handleDeleteCategory(record.code)}>
                <Button type="link" size="small" danger icon={<DeleteOutlined />} style={{ padding: 0 }}>{t('promptmanager.delete')}</Button>
              </Popconfirm>
            </>
          )}
        </Space>
      )
    }
  ]

  return (
    <>
      <style>{`
        .prompt-template-table .ant-table-thead > tr > th,
        .prompt-template-table .ant-table-tbody > tr > td {
          padding: 8px 12px !important;
          font-size: 14px !important;
        }
        .prompt-template-table .ant-table-thead > tr > th {
          font-weight: 600 !important;
        }
      `}</style>
    <Card
      title={t('promptmanager.promptTemplateTitle')}
      extra={
        <Space>
          <Button icon={<SettingOutlined />} size="small" onClick={() => { setCatEditingCode(null); catForm.resetFields(); setCatModalVisible(true); }}>{t('promptmanager.categoryMgmt')}</Button>
          <Upload accept=".json" showUploadList={false} beforeUpload={handleImport}>
            <Button icon={<ImportOutlined />} size="small">{t('promptmanager.importBtn')}</Button>
          </Upload>
          <Button icon={<ExportOutlined />} size="small" onClick={handleExport}>{t('promptmanager.exportBtn')}</Button>
          <Button icon={<ReloadOutlined />} size="small" onClick={fetchList}>{t('promptmanager.refresh')}</Button>
          <Button type="primary" icon={<PlusOutlined />} size="small" onClick={handleCreate}>{t('promptmanager.create')}</Button>
        </Space>
      }
    >
      <div style={{ marginBottom: 12, display: 'flex', gap: 8, alignItems: 'center' }}>
        <Select allowClear placeholder={t('promptmanager.selectCategory')} style={{ width: 160 }} value={filterCategory} onChange={setFilterCategory} options={categories.map(c => ({ value: c.code, label: c.label }))} />
        <Select allowClear placeholder={t('promptmanager.selectUser')} style={{ width: 140 }} value={filterUser} onChange={setFilterUser} options={userOptions.map(u => ({ value: u, label: u }))} />
        {filterCategory || filterUser ? <Button size="small" onClick={() => { setFilterCategory(''); setFilterUser('') }}>{t('promptmanager.clearFilter')}</Button> : null}
      </div>
      <Table
        dataSource={filteredTemplates}
        columns={columns}
        rowKey="id"
        loading={loading}
        rowSelection={{
          selectedRowKeys,
          onChange: setSelectedRowKeys,
          selections: [{ key: 'all', text: t('promptmanager.selectAll'), onSelect: (keys) => setSelectedRowKeys(keys) }]
        }}
        pagination={{ pageSize: 5, showTotal: (total) => t('promptmanager.totalItems', { total }) }}
        className="prompt-template-table"
      />
      {selectedRowKeys.length > 0 && (
        <div style={{ marginTop: 10, padding: '8px 12px', background: '#fff7e6', borderRadius: 6, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span>{t('promptmanager.selectedTemplates', { count: selectedRowKeys.length })}</span>
          <Space>
            <Popconfirm title={`确认${t('promptmanager.delete')}选中的 ${selectedRowKeys.length} 个模板？`} onConfirm={handleBatchDelete} okButtonProps={{ danger: true }}>
              <Button danger icon={<DeleteOutlined />} size="small">{t('promptmanager.delete')}选中</Button>
            </Popconfirm>
            <Button size="small" onClick={() => setSelectedRowKeys([])}>{t('promptmanager.clearSelection')}</Button>
          </Space>
        </div>
      )}

      <Divider />
      <Card title={t('promptmanager.smartPromptGen')} style={{ marginTop: 16 }}>
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <div>
            <Text strong>{t('promptmanager.promptNameOptional')}</Text>
            <Input placeholder={t('promptmanager.placeholderPromptName')} value={genName} onChange={(e) => setGenName(e.target.value)} style={{ marginTop: 8 }} />
          </div>
          <div>
            <Text strong>{t('promptmanager.promptRequirementDesc')}</Text>
            <Input.TextArea rows={4} placeholder={t('promptmanager.genPlaceholder')} value={genRequirement} onChange={(e) => setGenRequirement(e.target.value)} style={{ marginTop: 8 }} />
          </div>
          <div>
            <Text strong>{t('promptmanager.category')}</Text>
            <Select value={genCategory} onChange={setGenCategory} style={{ width: '100%', marginTop: 8 }} options={categoryOptions} />
          </div>
          <Space size={4}>
            <Button type="primary" icon={<RobotOutlined />} onClick={handleGenerate} loading={genLoading}>
              {genLoading ? t('promptmanager.aiGenerating') : t('promptmanager.generatePrompt')}
            </Button>
            <Upload accept=".txt,.md" showUploadList={false} beforeUpload={(file) => {
              const reader = new FileReader()
              reader.onload = (e) => { setGenRequirement(e.target.result); message.success(t('promptmanager.fileImported', { name: file.name })) }
              reader.readAsText(file)
              return false
            }}>
              <Button icon={<UploadOutlined />}>{t('promptmanager.importPromptFile')}</Button>
            </Upload>
          </Space>
          {genResult && (
            <div>
              <Alert message={t('promptmanager.genSuccess')} type="success" showIcon style={{ marginBottom: 12 }} />
              <div style={{ background: '#f5f5f5', padding: 12, borderRadius: 4, maxHeight: 300, overflow: 'auto' }}>
                <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all', fontFamily: 'monospace', fontSize: 12 }}>{genResult}</pre>
              </div>
              <Button type="primary" style={{ marginTop: 12 }} onClick={handleSaveGenerated}>{t('promptmanager.saveAsTemplate')}</Button>
            </div>
          )}
        </Space>
      </Card>

      {/* 模板{t('promptmanager.edit')}弹窗 */}
      <Modal title={editingId ? t('promptmanager.editTemplate') : t('promptmanager.newTemplate')} open={modalVisible} onOk={handleSave} onCancel={() => setModalVisible(false)} width={700} okText={t('promptmanager.save')}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label={t('promptmanager.templateNameLabel')} rules={[{ required: true }]}>
            <Input placeholder={t('promptmanager.placeholderName')} />
          </Form.Item>
          <Form.Item name="category" label={t('promptmanager.category')} rules={[{ required: true }]}>
            <Select options={categoryOptions} />
          </Form.Item>
          <Form.Item name="description" label={t('promptmanager.description')}>
            <Input placeholder={t('promptmanager.placeholderDescription')} />
          </Form.Item>
          <Form.Item name="content" label={<span>{t('promptmanager.templateContentLabel')} <Text type="secondary">({t('promptmanager.useRequirementPlaceholder', { placeholder: '{requirement}' })})</Text></span>} rules={[{ required: true }]}>
            <TextArea rows={10} style={{ fontFamily: 'monospace' }} placeholder={t('promptmanager.placeholderContent')} />
          </Form.Item>
        </Form>
      </Modal>

      {/* 查看弹窗 */}
      <Modal title={t('promptmanager.viewTemplate')} open={!!viewContent} onCancel={() => setViewContent(null)} footer={null} width={700}>
        {viewContent && (
          <div>
            <p><Text strong>{t('promptmanager.name')}：</Text>{viewContent.name}</p>
            <p><Text strong>{t('promptmanager.category')}：</Text><Tag color={categoryMap[viewContent.category]?.color}>{categoryMap[viewContent.category]?.label || viewContent.category}</Tag></p>
            <p><Text strong>{t('promptmanager.description')}：</Text>{viewContent.description || '-'}</p>
            {viewContent.fixes && (() => {
              try {
                const arr = JSON.parse(viewContent.fixes)
                if (arr && arr.length > 0) {
                  return <div style={{ marginBottom: 12 }}><Text strong>{t('promptmanager.fixSuggestions')}：</Text><ul style={{ margin: '4px 0', paddingLeft: 20 }}>{arr.map((s, i) => <li key={i} style={{ fontSize: 13, color: '#fa8c16', marginBottom: 2 }}>{s}</li>)}</ul></div>
                }
              } catch {}
              return null
            })()}
            <Divider />
            <Text strong>{t('promptmanager.templateContent')}：</Text>
            <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 4, maxHeight: 400, overflow: 'auto', whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: 12 }}>{viewContent.content}</pre>
          </div>
        )}
      </Modal>

      {/* 分类管理弹窗 */}
      <Modal title={t('promptmanager.categoryMgmt')} open={catModalVisible} onOk={handleSaveCategory} onCancel={() => setCatModalVisible(false)} width={600} okText={catEditingCode ? t('promptmanager.update') : t('promptmanager.create')}>
        {!catEditingCode && (
          <Alert message={t('promptmanager.systemCategoryUndeletable')} type="info" showIcon style={{ marginBottom: 16 }} />
        )}
        <Table dataSource={categories} columns={catColumns} rowKey="code" pagination={false} style={{ marginBottom: 16 }} className="prompt-template-table" />
        {catEditingCode === null && (
          <Card title={t('promptmanager.addCategory')} size="small">
            <Form form={catForm} layout="vertical">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name="code" label={t('promptmanager.categoryCode')} rules={[{ required: true, pattern: /^[a-z0-9_]+$/, message: t('promptmanager.ruleCategoryCode') }]}>
                    <Input placeholder={t('promptmanager.placeholderCode')} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name="label" label={t('promptmanager.displayName')} rules={[{ required: true }]}>
                    <Input placeholder={t('promptmanager.placeholderDisplayName')} />
                  </Form.Item>
                </Col>
              </Row>
              <Form.Item name="color" label={t('promptmanager.tagColor')} initialValue="default">
                <Select options={['default', 'blue', 'geekblue', 'cyan', 'green', 'lime', 'gold', 'orange', 'red', 'magenta', 'purple'].map(c => ({ value: c, label: c }))} />
              </Form.Item>
            </Form>
          </Card>
        )}
        {catEditingCode && (
          <Card title={`${t('promptmanager.edit')}分类：${catEditingCode}`} size="small">
            <Form form={catForm} layout="vertical">
              <Form.Item name="label" label={t('promptmanager.displayName')} rules={[{ required: true }]}>
                <Input />
              </Form.Item>
              <Form.Item name="color" label={t('promptmanager.tagColor')}>
                <Select options={['default', 'blue', 'geekblue', 'cyan', 'green', 'lime', 'gold', 'orange', 'red', 'magenta', 'purple'].map(c => ({ value: c, label: c }))} />
              </Form.Item>
            </Form>
          </Card>
        )}
      </Modal>
    </Card>
    </>
  )
}

export default PromptManager
