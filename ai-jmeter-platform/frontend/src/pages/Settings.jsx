import React, { useState, useEffect, useRef } from 'react'
import {
  Card, Form, Input, Button, message, Divider, Switch,
  Space, Typography, Alert, Tag, Descriptions, Row, Col,
  Tabs, Upload, Modal, List, Tooltip, Progress, Spin,
  Radio, notification, Checkbox, Select
} from 'antd'
import {
  SettingOutlined, KeyOutlined, ToolOutlined,
  SaveOutlined, ReloadOutlined, CheckCircleOutlined,
  ApiOutlined, ExperimentOutlined, DownloadOutlined,
  UploadOutlined, FileTextOutlined, WindowsOutlined,
  LinuxOutlined, CloudOutlined, LinkOutlined,
  DislikeOutlined, LikeOutlined, ExportOutlined,
  ImportOutlined, InfoCircleOutlined, DatabaseOutlined
} from '@ant-design/icons'
import { configApi } from '../services/api'
import { useTranslation } from 'react-i18next'

const { Title, Text, Paragraph } = Typography
const { TabPane } = Tabs
const { TextArea } = Input

function Settings() {
  const { t } = useTranslation()
  const [form] = Form.useForm()
  const [loading, setLoading] = useState(false)
  const [systemInfo, setSystemInfo] = useState({
    python: '3.11.0',
    flask: '3.0.3',
    react: '18.3.1',
    antd: '5.17.4'
  })

  // 连接测试状态
  const [openaiTesting, setOpenaiTesting] = useState(false)
  const [openaiTestResult, setOpenaiTestResult] = useState(null)
  const [jmeterTesting, setJmeterTesting] = useState(false)
  const [jmeterTestResult, setJmeterTestResult] = useState(null)
  const [nmapTesting, setNmapTesting] = useState(false)
  const [nmapTestResult, setNmapTestResult] = useState(null)

  // 平台类型
  const [platform, setPlatform] = useState('windows')

  // 数据库配置状态
  const [dbConnType, setDbConnType] = useState('host')  // 'host' 或 'url'
  const [dbTesting, setDbTesting] = useState(false)
  const [dbTestResult, setDbTestResult] = useState(null)
  const [configLoaded, setConfigLoaded] = useState(false)
  const [dbSavedConfig, setDbSavedConfig] = useState(null)
  const [dbSavePassword, setDbSavePassword] = useState(true)
  const [dbList, setDbList] = useState([])
  const [showAllDbs, setShowAllDbs] = useState(false)

  // 配置导入导出
  const [exportModalVisible, setExportModalVisible] = useState(false)
  const [exportData, setExportData] = useState('')
  const [importModalVisible, setImportModalVisible] = useState(false)
  const [importData, setImportData] = useState('')

  // 根据用户代理检测当前平台
  useEffect(() => {
    const ua = navigator.userAgent.toLowerCase()
    if (ua.includes('linux')) setPlatform('linux')
    else if (ua.includes('win')) setPlatform('windows')
    else if (ua.includes('mac')) setPlatform('macos')
  }, [])

  useEffect(() => {
    // 从 localStorage 加载配置（兼容旧格式）
    const savedConfig = localStorage.getItem('jmeter_ai_config')
    if (savedConfig) {
      try {
        const config = JSON.parse(savedConfig)
        // 过滤掉密码等敏感字段，避免覆盖用户输入
        const { db_password, openai_key, openaiApiKey, ...safeConfig } = config
        form.setFieldsValue(safeConfig)
        if (config.platform) {
          setPlatform(config.platform)
        }
      } catch (e) {
        // ignore
      }
    }

    // 从 localStorage 加载表单草稿（自动保存的配置）
    const savedForm = localStorage.getItem('jmeter_ai_settings_form')
    if (savedForm) {
      try {
        const formDraft = JSON.parse(savedForm)
        // 合并到表单，不覆盖已有值（已有值优先级更高）
        const existingValues = form.getFieldsValue()
        form.setFieldsValue({ ...formDraft, ...existingValues })
        if (formDraft.platform) {
          setPlatform(formDraft.platform)
        }
      } catch (e) {
        // ignore
      }
    }

    // 加载已保存的数据库配置
    loadDbConfig()
  }, [form])

  // 加载已保存的数据库配置
  const loadDbConfig = async () => {
    try {
      const res = await configApi.getDatabaseConfig()
      if (res.success && res.config) {
        setDbSavedConfig(res.config)
        setDbConnType(res.config.conn_type || 'host')
        // 回填完整表单（数据库 + OpenAI + JMeter）
        form.setFieldsValue({
          ...res.config.openai ? {
            openai_key: res.config.openai.api_key || '',
            openai_url: res.config.openai.base_url || '',
            openai_model: res.config.openai.model || '',
            openai_model_type: res.config.openai.model_type || 'openai_compatible',
          } : {},
          ...res.config.jmeter ? {
            jmeter_path: res.config.jmeter.path || '',
          } : {},
          ...res.config.nmap ? {
            nmap_path: res.config.nmap.path || '',
          } : {},
          ...res.config.nmap ? {
            nmap_path: res.config.nmap.path || '',
          } : {},
          db_conn_type: res.config.conn_type || 'host',
          db_url: res.config.url || '',
          db_host: res.config.host || '127.0.0.1',
          db_port: res.config.port || '3306',
          db_database: res.config.database || 'jmeter_ai_platform',
          db_username: res.config.username || 'root',
        })
        if (res.config.jmeter?.path) {
          const ua = navigator.userAgent.toLowerCase()
          if (ua.includes('linux')) setPlatform('linux')
          else if (ua.includes('win')) setPlatform('windows')
          else if (ua.includes('mac')) setPlatform('macos')
        }
      }
    } catch (e) {
      console.log('无已保存的数据库配置')
    } finally {
      setConfigLoaded(true)
    }
  }

  const handleSave = async (values) => {
    setLoading(true)
    try {
      // 保存到 localStorage（仅作草稿缓存）
      localStorage.setItem('jmeter_ai_config', JSON.stringify(values))

      // 同时保存配置到后端（数据库 + OpenAI + JMeter）
      const dbValues = form.getFieldsValue([
        'db_conn_type', 'db_url', 'db_host', 'db_port', 'db_database', 'db_username', 'db_password'
      ])
      const connType = dbValues.db_conn_type || dbConnType

      try {
        await configApi.saveDatabase({
          conn_type: connType,
          url: (dbValues.db_url || '').trim(),
          host: (dbValues.db_host || '').trim(),
          port: dbValues.db_port || '3306',
          database: (dbValues.db_database || '').trim(),
          username: dbValues.db_username || 'root',
          password: dbValues.db_password || '',
          openai: {
            api_key: values.openai_key && values.openai_key !== '***masked***' ? values.openai_key : '',
            base_url: values.openai_url || '',
            model: values.openai_model || '',
            timeout: values.openai_timeout || 120,
            model_type: values.openai_model_type || 'openai_compatible',
          },
          jmeter: {
            path: values.jmeter_path || '',
          },
          nmap: {
            path: values.nmap_path || '',
          },
        })
      } catch (e) {
        // 数据库保存失败不影响整体提示
        console.warn('配置保存失败:', e)
      }

      message.success(t('settings.saveSuccess'))
    } catch (error) {
      message.error(t('settings.saveFailed'))
    } finally {
      setLoading(false)
    }
  }

  const handleReset = () => {
    form.resetFields()
    setOpenaiTestResult(null)
    setJmeterTestResult(null)
    setNmapTestResult(null)
    setDbTestResult(null)
    // 同时清除 localStorage
    localStorage.removeItem('jmeter_ai_config')
    localStorage.removeItem('jmeter_ai_settings_form')
    message.info(t('settings.configReset'))
  }

  // 防抖保存表单值到 localStorage（排除密码字段）
  const saveTimerRef = useRef(null)
  const handleFormValuesChange = (_, allValues) => {
    // 过滤掉密码等敏感字段，不自动持久化
    const safeValues = {}
    const sensitiveKeys = ['openaiApiKey', 'jmeterPassword', 'db_password', 'password']
    Object.keys(allValues).forEach(key => {
      if (!sensitiveKeys.includes(key) && allValues[key] !== undefined && allValues[key] !== '' && allValues[key] !== null) {
        safeValues[key] = allValues[key]
      }
    })

    if (Object.keys(safeValues).length > 0) {
      // 防抖：500ms 后再保存
      if (saveTimerRef.current) clearTimeout(saveTimerRef.current)
      saveTimerRef.current = setTimeout(() => {
        try {
          localStorage.setItem('jmeter_ai_settings_form', JSON.stringify(safeValues))
        } catch (e) {
          // ignore quota exceeded
        }
      }, 500)
    }
  }

  // ==================== 1. AI 连接测试 ====================
  const handleTestOpenAI = async () => {
    const values = form.getFieldsValue(['openai_key', 'openai_url', 'openai_model', 'openai_model_type'])

    if (!values.openai_key && values.openai_model_type !== 'ollama') {
      message.warning(t('settings.pleaseEnterApiKey'))
      return
    }

    setOpenaiTesting(true)
    setOpenaiTestResult(null)

    try {
      const res = await configApi.testOpenAI({
        api_key: values.openai_key,
        base_url: values.openai_url,
        model: values.openai_model,
        model_type: values.openai_model_type || 'openai_compatible'
      })

      setOpenaiTestResult(res)

      if (res.success && res.connected) {
        notification.success({
          message: res.message || t('settings.aiConnectedSuccess'),
          description: t('settings.model') + ': ' + res.model + (res.response_preview ? ', ' + t('settings.response') + ': ' + res.response_preview.substring(0, 50) : ''),
          icon: <LikeOutlined style={{ color: '#52c41a' }} />
        })
      } else {
        notification.error({
          message: t('settings.openaiConnectFailed'),
          description: res.error,
          duration: 5,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setOpenaiTestResult({
        success: false,
        connected: false,
        error: error.message || t('settings.networkFailed')
      })
      notification.error({
        message: t('settings.connectionTestError'),
        description: error.message || t('settings.cannotConnectBackend'),
        duration: 5
      })
    } finally {
      setOpenaiTesting(false)
    }
  }

  // ==================== 2. JMeter 路径测试 ====================
  const handleTestJMeter = async () => {
    const values = form.getFieldsValue(['jmeter_path'])

    if (!values.jmeter_path) {
      message.warning(t('settings.pleaseEnterJmeterPath'))
      return
    }

    setJmeterTesting(true)
    setJmeterTestResult(null)

    try {
      const res = await configApi.testJMeter({
        jmeter_path: values.jmeter_path
      })

      setJmeterTestResult(res)

      if (res.success && res.valid) {
        // 自动持久化 JMeter 路径
        configApi.saveJMeter({ path: res.path || values.jmeter_path }).catch(() => {})
        notification.success({
          message: t('settings.jmeterPathValid'),
          description: res.version,
          icon: <LikeOutlined style={{ color: '#52c41a' }} />
        })
      } else {
        notification.error({
          message: t('settings.jmeterPathInvalid'),
          description: res.error,
          duration: 8,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setJmeterTestResult({
        success: false,
        valid: false,
        error: error.message || t('settings.networkFailed')
      })
      notification.error({
        message: t('settings.pathTestError'),
        description: error.message || t('settings.cannotConnectBackend'),
        duration: 5
      })
    } finally {
      setJmeterTesting(false)
    }
  }

  const handleTestNmap = async () => {
    const values = form.getFieldsValue(['nmap_path'])

    if (!values.nmap_path) {
      message.warning(t('settings.pleaseEnterNmapPath'))
      return
    }

    setNmapTesting(true)
    setNmapTestResult(null)

    try {
      const res = await configApi.testNmap({
        nmap_path: values.nmap_path
      })

      setNmapTestResult(res)

      if (res.success && res.valid) {
        configApi.saveNmap({ path: res.path || values.nmap_path }).catch(() => {})
        notification.success({
          message: t('settings.nmapPathValid'),
          description: res.version,
          icon: <LikeOutlined style={{ color: '#52c41a' }} />
        })
      } else {
        notification.error({
          message: t('settings.nmapPathInvalid'),
          description: res.error,
          duration: 8,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setNmapTestResult({
        success: false,
        valid: false,
        error: error.message || t('settings.networkFailed')
      })
      notification.error({
        message: t('settings.pathTestError'),
        description: error.message || t('settings.cannotConnectBackend'),
        duration: 5
      })
    } finally {
      setNmapTesting(false)
    }
  }

  // 平台切换时自动更新路径
  const handlePlatformChange = (e) => {
    const newPlatform = e.target.value
    setPlatform(newPlatform)

    const defaultPaths = {
      windows: 'C:\\tool\\apache-jmeter-5.6\\apache-jmeter-5.6\\bin\\jmeter.bat',
      linux: '/opt/jmeter/bin/jmeter',
      macos: '/usr/local/bin/jmeter'
    }

    form.setFieldsValue({ jmeter_path: defaultPaths[newPlatform] })
    setJmeterTestResult(null)
  }

  // ==================== 数据库连接测试 ====================
  const handleTestDatabase = async () => {
    const values = form.getFieldsValue([
      'db_conn_type', 'db_url', 'db_host', 'db_port', 'db_database', 'db_username', 'db_password'
    ])

    const connType = values.db_conn_type || dbConnType

    if (connType === 'url') {
      if (!values.db_url || !values.db_url.trim()) {
        message.warning(t('settings.pleaseEnterDbUrl'))
        return
      }
    } else {
      if (!values.db_host || !values.db_host.trim()) {
        message.warning(t('settings.pleaseEnterHost'))
        return
      }
      if (!values.db_database || !values.db_database.trim()) {
        message.warning(t('settings.pleaseEnterDbName'))
        return
      }
    }

    setDbTesting(true)
    setDbTestResult(null)

    try {
      const res = await configApi.testDatabase({
        conn_type: connType,
        url: (values.db_url || '').trim(),
        host: (values.db_host || '').trim(),
        port: values.db_port || '3306',
        database: (values.db_database || '').trim(),
        username: values.db_username || 'root',
        password: values.db_password || '',
        save_password: dbSavePassword
      })

      setDbTestResult(res)

      if (res.success && res.connected) {
        notification.success({
          message: t('settings.dbConnectedSuccess'),
          description: (
            <div>
              <p><strong>{t('settings.mysqlVersion')}：</strong>{res.server_info?.version}</p>
              <p><strong>{t('settings.responseTime')}：</strong>{res.response_time}s</p>
              <p><strong>{t('settings.tableCount')}：</strong>{res.server_info?.table_count} {t('settings.tablesUnit')}</p>
            </div>
          ),
          icon: <LikeOutlined style={{ color: '#52c41a' }} />,
          duration: 5
        })
        // 更新数据库列表
        if (res.server_info?.databases) {
          setDbList(res.server_info.databases)
        }
        // 如果保存成功，更新已保存配置状态
        if (res.saved) {
          loadDbConfig()
        }
      } else {
        notification.error({
          message: t('settings.dbConnectFailed'),
          description: res.error,
          duration: 8,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setDbTestResult({
        success: false,
        connected: false,
        error: error.message || t('settings.networkFailed')
      })
      notification.error({
        message: t('settings.connectionTestError'),
        description: error.message || t('settings.cannotConnectBackend'),
        duration: 5
      })
    } finally {
      setDbTesting(false)
    }
  }

  // 保存数据库配置（不测试直接保存）
  const handleSaveDbConfig = async () => {
    const values = form.getFieldsValue([
      'db_conn_type', 'db_url', 'db_host', 'db_port', 'db_database', 'db_username', 'db_password'
    ])

    const connType = values.db_conn_type || dbConnType

    if (connType === 'url' && (!values.db_url || !values.db_url.trim())) {
      message.warning(t('settings.pleaseEnterDbUrl'))
      return
    }
    if (connType === 'host' && (!values.db_host || !values.db_database)) {
      message.warning(t('settings.pleaseFillHostAndDb'))
      return
    }

    try {
      const res = await configApi.saveDatabase({
        conn_type: connType,
        url: (values.db_url || '').trim(),
        host: (values.db_host || '').trim(),
        port: values.db_port || '3306',
        database: (values.db_database || '').trim(),
        username: values.db_username || 'root',
        password: values.db_password || ''
      })

      if (res.success) {
        message.success(t('settings.dbConfigSaved'))
        loadDbConfig()
      }
    } catch (error) {
      message.error(t('settings.saveFailedMsg', { msg: error.message }))
    }
  }

  // ==================== 3. 配置导出 ====================
  const handleExport = async () => {
    try {
      const res = await configApi.export()
      if (res.success) {
        const formValues = form.getFieldsValue()
        // 直接用后端返回的完整配置（来自 db_config.json），不再覆盖 openai/jmeter 字段
        const fullConfig = {
          ...res.config,
          platform: platform,
          advanced: {
            auto_save: formValues.auto_save,
            debug_mode: formValues.debug_mode
          }
        }

        setExportData(JSON.stringify(fullConfig, null, 2))
        setExportModalVisible(true)
        message.success(t('settings.exportSuccess'))
      }
    } catch (error) {
      message.error(t('settings.exportFailedMsg', { msg: error.message }))
    }
  }

  const handleDownloadExport = () => {
    const blob = new Blob([exportData], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `jmeter-ai-config-${new Date().toISOString().slice(0, 10)}.json`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    message.success(t('settings.configDownloaded'))
  }

  // ==================== 4. 配置导入 ====================
  const handleImport = () => {
    setImportModalVisible(true)
    setImportData('')
  }

  const handleImportSubmit = async () => {
    try {
      let config
      try {
        config = JSON.parse(importData)
      } catch (e) {
        message.error(t('settings.jsonFormatError'))
        return
      }

      const res = await configApi.import({ config })
      if (res.success) {
        // 应用配置到表单
        const imported = res.config
        form.setFieldsValue({
          openai_key: imported.openai?.api_key || '',
          openai_url: imported.openai?.base_url || '',
          openai_model: imported.openai?.model || '',
          openai_model_type: imported.openai?.model_type || 'openai_compatible',
          jmeter_path: imported.jmeter?.path || '',
          auto_save: imported.advanced?.auto_save ?? true,
          debug_mode: imported.advanced?.debug_mode ?? false
        })

        if (imported.platform) {
          setPlatform(imported.platform)
        }

        // 保存到 localStorage
        localStorage.setItem('jmeter_ai_config', JSON.stringify(form.getFieldsValue()))

        setImportModalVisible(false)
        message.success(t('settings.importSuccess'))
      }
    } catch (error) {
      message.error(t('settings.importFailedMsg', { msg: error.message }))
    }
  }

  const handleImportFile = (file) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      setImportData(e.target.result)
      message.success(t('settings.fileReadSuccess'))
    }
    reader.onerror = () => {
      message.error(t('settings.fileReadFailed'))
    }
    reader.readAsText(file)
    return false
  }

  if (!configLoaded) {
    return <Spin tip={t('settings.loadingConfig')} style={{ width: '100%', marginTop: 100 }} />
  }

  return (
    <div className="fade-in">
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={16}>
          <Card
            title={
              <Space>
                <SettingOutlined />
                <span>{t('settings.systemConfig')}</span>
              </Space>
            }
            extra={
              <Space>
                <Button icon={<ExportOutlined />} onClick={handleExport}>
                  {t('settings.exportConfig')}
                </Button>
                <Button icon={<ImportOutlined />} onClick={handleImport}>
                  {t('settings.importConfig')}
                </Button>
              </Space>
            }
            bordered={false}
          >
            <Form
              form={form}
              layout="vertical"
              onFinish={handleSave}
              onValuesChange={handleFormValuesChange}
              initialValues={{
                jmeter_path: 'C:\\tool\\apache-jmeter-5.6\\apache-jmeter-5.6\\bin\\jmeter.bat',
                nmap_path: '/usr/bin/nmap',
                openai_key: '',
                openai_timeout: 120,
                auto_save: true,
                debug_mode: false
              }}
            >
              {/* ==================== AI 模型配置 ==================== */}
              <Divider orientation="left">
                <Space>
                  <CloudOutlined />
                  <span>{t('settings.aiModelConfig')}</span>
                </Space>
              </Divider>

              <Form.Item
                label={t('settings.modelType')}
                name="openai_model_type"
                extra={t('settings.selectAiProvider')}
              >
                <Select placeholder={t('settings.selectModelType')} onChange={(value) => {
                  const defaults = {
                    openai_compatible: { url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'deepseek-v4-pro' },
                    dashscope: { url: 'https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation', model: 'deepseek-v4-pro' },
                    ollama: { url: 'http://localhost:11434', model: 'qwen2.5:7b' },
                    qianfan: { url: 'https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat', model: 'ernie-4.0-8k' },
                    zhipu: { url: 'https://open.bigmodel.cn/api/paas/v4', model: 'glm-4' },
                  }
                  const d = defaults[value] || defaults.openai_compatible
                  form.setFieldsValue({ openai_url: d.url, openai_model: d.model })
                }}>
                <Select.Option value="openai_compatible">{t('settings.optOpenaiCompatible')}</Select.Option>
                <Select.Option value="dashscope">{t('settings.optDashscope')}</Select.Option>
                <Select.Option value="ollama">{t('settings.optOllama')}</Select.Option>
                <Select.Option value="qianfan">{t('settings.optQianfan')}</Select.Option>
                <Select.Option value="zhipu">{t('settings.optZhipu')}</Select.Option>
              </Select>
              </Form.Item>

              <Form.Item
                label={t('settings.apiKey')}
                name="openai_key"
                rules={[{ required: true, message: t('settings.ruleEnterApiKey') }]}
                extra={t('settings.apiKeyExtra')}
              >
                <Input.Password
                  prefix={<KeyOutlined />}
                  placeholder="sk-..."
                />
              </Form.Item>

              <Form.Item
                label={t('settings.apiUrl')}
                name="openai_url"
                extra={t('settings.apiUrlExtra')}
              >
                <Input
                  prefix={<LinkOutlined />}
                  placeholder="https://dashscope.aliyuncs.com/..."
                />
              </Form.Item>

              <Form.Item
                label={t('settings.modelName')}
                name="openai_model"
                extra={t('settings.modelNameExtra')}
              >
                <Input
                  prefix={<ApiOutlined />}
                  placeholder="deepseek-v4-pro"
                />
              </Form.Item>

              <Form.Item
                label={t('settings.timeoutSec')}
                name="openai_timeout"
                extra={t('settings.timeoutExtra')}
              >
                <Input
                  type="number"
                  min={10}
                  max={600}
                  placeholder="120"
                />
              </Form.Item>

              {/* OpenAI 连接测试 */}
              <Form.Item>
                <Card
                  size="small"
                  title={
                    <Space>
                      <ExperimentOutlined />
                      <span>{t('settings.connectionTest')}</span>
                    </Space>
                  }
                  style={{ background: '#fafafa' }}
                >
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Button
                      type="primary"
                      icon={openaiTesting ? <Spin size="small" /> : <ApiOutlined />}
                      onClick={handleTestOpenAI}
                      loading={openaiTesting}
                      block
                    >
                      {openaiTesting ? t('settings.testing') : t('settings.testAiConnection')}
                    </Button>

                    {openaiTestResult && (
                      <Alert
                        message={openaiTestResult.connected ? t('settings.connectedSuccess') : t('settings.connectFailed')}
                        description={
                          <div>
                            {openaiTestResult.connected ? (
                              <div>
                                <p><Text strong>{t('settings.model')}：</Text>{openaiTestResult.model}</p>
                                <p><Text strong>{t('settings.responseTime')}：</Text>{(openaiTestResult.response_time * 1000).toFixed(0)} ms</p>
                              </div>
                            ) : (
                              <div>
                                <p><Text strong type="danger">{t('settings.errorType')}：</Text>{openaiTestResult.error_type}</p>
                                <p><Text strong type="danger">{t('settings.errorInfo')}：</Text>{openaiTestResult.error}</p>
                                {openaiTestResult.status_code && (
                                  <p><Text strong>{t('settings.httpStatusCode')}：</Text>{openaiTestResult.status_code}</p>
                                )}
                                {openaiTestResult.details && (
                                  <details>
                                    <summary>{t('settings.viewDetailResponse')}</summary>
                                    <pre style={{ marginTop: 8, fontSize: 12, background: '#f5f5f5', padding: 8 }}>
                                      {JSON.stringify(openaiTestResult.details, null, 2)}
                                    </pre>
                                  </details>
                                )}
                              </div>
                            )}
                          </div>
                        }
                        type={openaiTestResult.connected ? 'success' : 'error'}
                        showIcon={false}
                      />
                    )}
                  </Space>
                </Card>
              </Form.Item>

              {/* ==================== JMeter 配置 ==================== */}
              <Divider orientation="left">
                <Space>
                  <ToolOutlined />
                  <span>{t('settings.jmeterConfig')}</span>
                </Space>
              </Divider>

              <Form.Item label={t('settings.osPlatform')}>
                <Radio.Group value={platform} onChange={handlePlatformChange}>
                  <Radio.Button value="windows">
                    <Space><WindowsOutlined /> Windows</Space>
                  </Radio.Button>
                  <Radio.Button value="linux">
                    <Space><LinuxOutlined /> Linux</Space>
                  </Radio.Button>
                  <Radio.Button value="macos">
                    <Space><ToolOutlined /> macOS</Space>
                  </Radio.Button>
                </Radio.Group>
              </Form.Item>

              <Form.Item
                label={t('settings.jmeterPath')}
                name="jmeter_path"
                rules={[{ required: true, message: t('settings.ruleEnterJmeterPath') }]}
                extra={
                  <div>
                    <p>{t('settings.jmeterWinPathExample')}</p>
                    <p>{t('settings.jmeterLinuxPathExample')}</p>
                    <p>{t('settings.jmeterMacPathExample')}</p>
                  </div>
                }
              >
                <Input
                  prefix={<ToolOutlined />}
                  placeholder={
                    platform === 'windows' 
                      ? 'C:\\tool\\apache-jmeter-5.6\\bin\\jmeter.bat'
                      : platform === 'linux'
                        ? '/opt/jmeter/bin/jmeter'
                        : '/usr/local/bin/jmeter'
                  }
                />
              </Form.Item>

              {/* JMeter 路径测试 */}
              <Form.Item>
                <Card
                  size="small"
                  title={
                    <Space>
                      <ExperimentOutlined />
                      <span>{t('settings.pathVerification')}</span>
                    </Space>
                  }
                  style={{ background: '#fafafa' }}
                >
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Button
                      type="primary"
                      icon={jmeterTesting ? <Spin size="small" /> : <ToolOutlined />}
                      onClick={handleTestJMeter}
                      loading={jmeterTesting}
                      block
                    >
                      {jmeterTesting ? t('settings.verifying') : t('settings.verifyJmeterPath')}
                    </Button>

                    {jmeterTestResult && (
                      <Alert
                        message={jmeterTestResult.valid ? t('settings.pathValid') : t('settings.pathInvalid')}
                        description={
                          <div>
                            {jmeterTestResult.valid ? (
                              <div>
                                <p><Text strong>{t('settings.version')}：</Text>{jmeterTestResult.version}</p>
                                <p><Text strong>{t('settings.path')}：</Text><Text copyable>{jmeterTestResult.path}</Text></p>
                              </div>
                            ) : (
                              <div>
                                <p><Text strong type="danger">{t('settings.errorType')}：</Text>{jmeterTestResult.error_type}</p>
                                <p><Text strong type="danger">{t('settings.errorInfo')}：</Text>{jmeterTestResult.error}</p>

                                {jmeterTestResult.fix_command && (
                                  <Alert
                                    message={t('settings.fixSuggestion')}
                                    description={
                                      <div>
                                        <p>{t('settings.fixPermissionCmd')}：</p>
                                        <pre style={{ background: '#f5f5f5', padding: 8, marginTop: 8 }}>
                                          {jmeterTestResult.fix_command}
                                        </pre>
                                      </div>
                                    }
                                    type="warning"
                                    showIcon
                                    style={{ marginTop: 12 }}
                                  />
                                )}

                                {jmeterTestResult.suggestions && (
                                  <div style={{ marginTop: 12 }}>
                                    <Text strong>{t('settings.suggestions')}：</Text>
                                    <List
                                      size="small"
                                      dataSource={jmeterTestResult.suggestions}
                                      renderItem={item => (
                                        <List.Item>
                                          <Text type="secondary">• {item}</Text>
                                        </List.Item>
                                      )}
                                    />
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        }
                        type={jmeterTestResult.valid ? 'success' : 'error'}
                        showIcon={false}
                      />
                    )}
                  </Space>
                </Card>
              </Form.Item>

              {/* ==================== Nmap 配置 ==================== */}
              <Divider orientation="left">
                <Space>
                  <ToolOutlined />
                  <span>{t('settings.nmapConfig')}</span>
                </Space>
              </Divider>

              <Form.Item
                label={t('settings.nmapPath')}
                name="nmap_path"
                extra={
                  <div>
                    <p>{t('settings.nmapLinuxPathExample')}</p>
                    <p>{t('settings.nmapWinPathExample')}</p>
                    <p>{t('settings.nmapContainerPathExample')}</p>
                  </div>
                }
              >
                <Input
                  prefix={<ToolOutlined />}
                  placeholder="/usr/bin/nmap"
                />
              </Form.Item>

              {/* Nmap 路径测试 */}
              <Form.Item>
                <Card
                  size="small"
                  title={
                    <Space>
                      <ExperimentOutlined />
                      <span>{t('settings.pathVerification')}</span>
                    </Space>
                  }
                  style={{ background: '#fafafa' }}
                >
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Button
                      type="primary"
                      icon={nmapTesting ? <Spin size="small" /> : <ToolOutlined />}
                      onClick={handleTestNmap}
                      loading={nmapTesting}
                      block
                    >
                      {nmapTesting ? t('settings.verifying') : t('settings.verifyNmapPath')}
                    </Button>

                    {nmapTestResult && (
                      <Alert
                        message={nmapTestResult.valid ? t('settings.pathValid') : t('settings.pathInvalid')}
                        description={
                          <div>
                            {nmapTestResult.valid ? (
                              <div>
                                <p><Text strong>{t('settings.version')}：</Text>{nmapTestResult.version}</p>
                                <p><Text strong>{t('settings.path')}：</Text><Text copyable>{nmapTestResult.path}</Text></p>
                              </div>
                            ) : (
                              <div>
                                <p><Text strong type="danger">{t('settings.errorType')}：</Text>{nmapTestResult.error_type}</p>
                                <p><Text strong type="danger">{t('settings.errorInfo')}：</Text>{nmapTestResult.error}</p>

                                {nmapTestResult.suggestions && (
                                  <div style={{ marginTop: 12 }}>
                                    <Text strong>{t('settings.suggestions')}：</Text>
                                    <List
                                      size="small"
                                      dataSource={nmapTestResult.suggestions}
                                      renderItem={item => (
                                        <List.Item>
                                          <Text type="secondary">• {item}</Text>
                                        </List.Item>
                                      )}
                                    />
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        }
                        type={nmapTestResult.valid ? 'success' : 'error'}
                        showIcon={false}
                      />
                    )}
                  </Space>
                </Card>
              </Form.Item>

              {/* ==================== 数据库配置 ==================== */}
              <Divider orientation="left">
                <Space>
                  <DatabaseOutlined />
                  <span>{t('settings.databaseConfig')}</span>
                </Space>
              </Divider>

              {/* 连接方式选择 */}
              <Form.Item label={t('settings.connType')}>
                <Radio.Group
                  value={dbConnType}
                  onChange={(e) => {
                    setDbConnType(e.target.value)
                    form.setFieldsValue({
                      db_conn_type: e.target.value,
                      db_host: '',
                      db_port: '3306',
                      db_database: ''
                    })
                    setDbTestResult(null)
                  }}
                >
                  <Radio.Button value="host">
                    <Space>{t('settings.hostConn')}</Space>
                  </Radio.Button>
                  <Radio.Button value="url">
                    <Space>URL</Space>
                  </Radio.Button>
                </Radio.Group>
              </Form.Item>

              {dbConnType === 'url' ? (
                // URL 连接方式
                <>
                  <Form.Item
                    label="URL"
                    name="db_url"
                    rules={[{ required: true, message: t('settings.ruleEnterDbUrl') }]}
                    extra={t('settings.dbUrlExample')}
                  >
                    <Input
                      prefix={<LinkOutlined />}
                      placeholder="jdbc:mysql://127.0.0.1:3306/ylsh"
                      style={{ fontFamily: 'monospace' }}
                    />
                  </Form.Item>
                  <Row gutter={12}>
                    <Col span={16}>
                      <Form.Item label={t('settings.host')} name="db_host">
                        <Input placeholder="127.0.0.1" disabled />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label={t('settings.port')} name="db_port">
                        <Input placeholder="3306" disabled />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Form.Item label={t('settings.database')} name="db_database">
                    <Input placeholder="ylsh" disabled />
                  </Form.Item>
                </>
              ) : (
                // 主机连接方式
                <>
                  <Form.Item
                    label="URL"
                    name="db_url"
                    extra={t('settings.urlAutoGen')}
                  >
                    <Input
                      prefix={<LinkOutlined />}
                      placeholder="jdbc:mysql://127.0.0.1:3306/ylsh"
                      disabled
                      style={{ fontFamily: 'monospace', background: '#f5f5f5' }}
                    />
                  </Form.Item>
                  <Row gutter={12}>
                    <Col span={16}>
                      <Form.Item
                        label={t('settings.host')}
                        name="db_host"
                        rules={[{ required: true, message: t('settings.ruleEnterHost') }]}
                      >
                        <Input placeholder="127.0.0.1" />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label={t('settings.port')} name="db_port">
                        <Input placeholder="3306" />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Form.Item
                    label={t('settings.database')}
                    name="db_database"
                    rules={[{ required: true, message: t('settings.ruleEnterDbName') }]}
                    extra={
                      <Space>
                        <Checkbox
                          checked={showAllDbs}
                          onChange={(e) => setShowAllDbs(e.target.checked)}
                        >
                          {t('settings.showAllDbs')}
                        </Checkbox>
                        {dbList.length > 0 && showAllDbs && (
                          <Select
                            style={{ width: 200 }}
                            placeholder={t('settings.selectExistingDb')}
                            size="small"
                            onChange={(val) => form.setFieldsValue({ db_database: val })}
                            showSearch
                            optionFilterProp="label"
                            options={dbList.map(db => ({ label: db, value: db }))}
                          />
                        )}
                      </Space>
                    }
                  >
                    <Input placeholder="ylsh" />
                  </Form.Item>
                </>
              )}

              {/* 身份验证 */}
              <Card
                size="small"
                title={t('settings.authTitle')}
                style={{ background: '#fafafa', marginBottom: 16 }}
              >
                <Form.Item
                  label={t('settings.username')}
                  name="db_username"
                  initialValue="root"
                >
                  <Input placeholder="root" />
                </Form.Item>
                <Form.Item
                  label={t('settings.password')}
                  name="db_password"
                  extra={
                    <Checkbox
                      checked={dbSavePassword}
                      onChange={(e) => setDbSavePassword(e.target.checked)}
                    >
                      {t('settings.savePasswordHint')}
                    </Checkbox>
                  }
                >
                  <Input.Password placeholder={t('settings.enterDbPassword')} />
                </Form.Item>
              </Card>

              {/* 已保存的配置提示 */}
              {dbSavedConfig && (
                <Alert
                  message={`${t('settings.savedConfig')}：${dbSavedConfig.host || ''}:${dbSavedConfig.port || ''}/${dbSavedConfig.database || ''}`}
                  description={
                    <Space>
                      <Tag color="blue">{dbSavedConfig.conn_type === 'url' ? t('settings.urlConn') : t('settings.hostConn')}</Tag>
                      <Tag color="green">{dbSavedConfig.username || 'root'}</Tag>
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        {t('settings.savedAt')} {dbSavedConfig.saved_at ? new Date(dbSavedConfig.saved_at).toLocaleString() : '-'}
                      </Text>
                    </Space>
                  }
                  type="info"
                  showIcon
                  closable
                  onClose={() => setDbSavedConfig(null)}
                  style={{ marginBottom: 16 }}
                />
              )}

              {/* 数据库连接测试 + 保存 */}
              <Form.Item>
                <Card
                  size="small"
                  title={
                    <Space>
                      <ExperimentOutlined />
                      <span>{t('settings.connectionTestAndSave')}</span>
                    </Space>
                  }
                  style={{ background: '#fafafa' }}
                >
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Space style={{ width: '100%', justifyContent: 'space-between' }}>
                      <Button
                        type="primary"
                        icon={dbTesting ? <Spin size="small" /> : <ApiOutlined />}
                        onClick={handleTestDatabase}
                        loading={dbTesting}
                        style={{ minWidth: 180 }}
                      >
                        {dbTesting ? t('settings.dbTesting') : t('settings.testDbConnection')}
                      </Button>
                      <Button
                        icon={<SaveOutlined />}
                        onClick={handleSaveDbConfig}
                      >
                        {t('settings.saveOnly')}
                      </Button>
                    </Space>

                    {dbTestResult && (
                      <Alert
                        message={dbTestResult.connected ? t('settings.connectedSuccess') : t('settings.connectFailed')}
                        description={
                          <div>
                            {dbTestResult.connected ? (
                              <div>
                                <Row gutter={[16, 8]}>
                                  <Col span={12}><Text strong>{t('settings.mysqlVersion')}：</Text>{dbTestResult.server_info?.version}</Col>
                                  <Col span={12}><Text strong>{t('settings.responseTime')}：</Text>{dbTestResult.response_time}s</Col>
                                  <Col span={12}><Text strong>{t('settings.tableCount')}：</Text>{dbTestResult.server_info?.table_count} {t('settings.tablesUnit')}</Col>
                                  <Col span={12}><Text strong>{t('settings.saved')}：</Text>{dbTestResult.saved ? t('settings.yes') : t('settings.no')}</Col>
                                </Row>
                                {dbTestResult.server_info?.tables?.length > 0 && (
                                  <div style={{ marginTop: 8 }}>
                                    <Text strong>{t('settings.tableList')}：</Text>
                                    <div style={{ maxHeight: 120, overflowY: 'auto', background: '#fff', padding: '4px 8px', borderRadius: 4, marginTop: 4 }}>
                                      {dbTestResult.server_info.tables.map((t, i) => (
                                        <Tag key={i} style={{ margin: '2px 4px 2px 0' }}>{t}</Tag>
                                      ))}
                                    </div>
                                  </div>
                                )}
                              </div>
                            ) : (
                              <div>
                                <p><Text strong type="danger">{t('settings.errorType')}：</Text>{dbTestResult.error_type}</p>
                                <p><Text strong type="danger">{t('settings.errorInfo')}：</Text>{dbTestResult.error}</p>
                                {dbTestResult.error_code && (
                                  <p><Text strong>{t('settings.errorCode')}：</Text>{dbTestResult.error_code}</p>
                                )}
                              </div>
                            )}
                          </div>
                        }
                        type={dbTestResult.connected ? 'success' : 'error'}
                        showIcon={false}
                      />
                    )}
                  </Space>
                </Card>
              </Form.Item>

              {/* ==================== 高级选项 ==================== */}
              <Divider orientation="left">{t('settings.advancedOptions')}</Divider>

              <Form.Item
                label={t('settings.autoSaveReport')}
                name="auto_save"
                valuePropName="checked"
              >
                <Switch />
              </Form.Item>

              <Form.Item
                label={t('settings.debugMode')}
                name="debug_mode"
                valuePropName="checked"
                extra={t('settings.debugModeExtra')}
              >
                <Switch />
              </Form.Item>

              <Form.Item>
                <Space>
                  <Button
                    type="primary"
                    icon={<SaveOutlined />}
                    htmlType="submit"
                    loading={loading}
                  >
                    {t('settings.saveConfig')}
                  </Button>
                  <Button
                    icon={<ReloadOutlined />}
                    onClick={handleReset}
                  >
                    {t('settings.reset')}
                  </Button>
                </Space>
              </Form.Item>
            </Form>
          </Card>
        </Col>

        <Col xs={24} lg={8}>
          <Card title={t('settings.systemInfo')} bordered={false}>
            <Descriptions column={1} size="small">
              <Descriptions.Item label={t('settings.backendFramework')}>
                <Tag color="blue">Flask {systemInfo.flask}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t('settings.pythonVersion')}>
                <Tag color="green">{systemInfo.python}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t('settings.frontendFramework')}>
                <Tag color="cyan">React {systemInfo.react}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t('settings.uiLibrary')}>
                <Tag color="purple">Ant Design {systemInfo.antd}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t('settings.currentPlatform')}>
                <Tag color="orange">
                  {platform === 'windows' ? <WindowsOutlined /> : platform === 'linux' ? <LinuxOutlined /> : <ToolOutlined />}
                  {' '}{platform.toUpperCase()}
                </Tag>
              </Descriptions.Item>
            </Descriptions>

            <Divider />

            <Alert
              message={t('settings.systemStatus')}
              description={
                <Space direction="vertical">
                  <Text><CheckCircleOutlined style={{ color: '#52c41a' }} /> {t('settings.backendNormal')}</Text>
                  <Text><CheckCircleOutlined style={{ color: '#52c41a' }} /> {t('settings.aiApiNormal')}</Text>
                  <Text><CheckCircleOutlined style={{ color: '#52c41a' }} /> {t('settings.fileStorageNormal')}</Text>
                </Space>
              }
              type="success"
              showIcon={false}
            />

            <Divider />

            <div style={{ textAlign: 'center', color: '#8c8c8c', fontSize: 12 }}>
              <p>JMeter AI Test Platform v1.0.0</p>
              <p>© 2026 All Rights Reserved</p>
            </div>
          </Card>
        </Col>
      </Row>

      {/* ==================== 导出配置模态框 ==================== */}
      <Modal
        title={t('settings.exportConfigTitle')}
        open={exportModalVisible}
        onCancel={() => setExportModalVisible(false)}
        width={700}
        footer={[
          <Button key="close" onClick={() => setExportModalVisible(false)}>
            {t('settings.close')}
          </Button>,
          <Button
            key="copy"
            onClick={() => {
              navigator.clipboard.writeText(exportData)
              message.success(t('settings.copiedToClipboard'))
            }}
          >
            {t('settings.copyToClipboard')}
          </Button>,
          <Button
            key="download"
            type="primary"
            icon={<DownloadOutlined />}
            onClick={handleDownloadExport}
          >
            {t('settings.downloadJsonFile')}
          </Button>
        ]}
      >
        <Alert
          message={t('settings.exportGuide')}
          description={t('settings.exportGuideDesc')}
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
        />
        <TextArea
          value={exportData}
          rows={16}
          readOnly
          style={{ fontFamily: 'monospace', fontSize: 12 }}
        />
      </Modal>

      {/* ==================== 导入配置模态框 ==================== */}
      <Modal
        title={t('settings.importConfigTitle')}
        open={importModalVisible}
        onCancel={() => setImportModalVisible(false)}
        width={700}
        footer={[
          <Button key="close" onClick={() => setImportModalVisible(false)}>
            {t('settings.cancel')}
          </Button>,
          <Button
            key="import"
            type="primary"
            icon={<ImportOutlined />}
            onClick={handleImportSubmit}
            disabled={!importData.trim()}
          >
            {t('settings.confirmImport')}
          </Button>
        ]}
      >
        <Space direction="vertical" style={{ width: '100%' }} size="large">
          <Alert
            message={t('settings.importGuide')}
            description={t('settings.importGuideDesc')}
            type="warning"
            showIcon
          />

          <Upload
            accept=".json"
            showUploadList={false}
            beforeUpload={handleImportFile}
          >
            <Button icon={<UploadOutlined />}>{t('settings.uploadConfigFile')}</Button>
          </Upload>

          <TextArea
            rows={12}
            placeholder={t('settings.pasteJsonContent')}
            value={importData}
            onChange={(e) => setImportData(e.target.value)}
            style={{ fontFamily: 'monospace', fontSize: 12 }}
          />
        </Space>
      </Modal>
    </div>
  )
}

export default Settings
