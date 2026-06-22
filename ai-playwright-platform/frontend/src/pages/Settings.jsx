import React, { useState, useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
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
  ImportOutlined, InfoCircleOutlined, DatabaseOutlined,
  BarChartOutlined
} from '@ant-design/icons'
import { configApi } from '../services/api'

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
  const [PlaywrightTesting, setPlaywrightTesting] = useState(false)
  const [PlaywrightTestResult, setPlaywrightTestResult] = useState(null)
  const [PyunitTesting, setPyunitTesting] = useState(false)
  const [PyunitTestResult, setPyunitTestResult] = useState(null)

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
    const savedConfig = localStorage.getItem('Playwright_ai_config')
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
    const savedForm = localStorage.getItem('Playwright_ai_settings_form')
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
        // 回填完整表单（数据库 + OpenAI + Playwright）
        form.setFieldsValue({
          ...res.config.openai ? {
            openai_key: res.config.openai.api_key || '',
            openai_url: res.config.openai.base_url || '',
            openai_model: res.config.openai.model || '',
            openai_model_type: res.config.openai.model_type || 'openai_compatible',
          } : {},
          ...res.config.playwright ? {
            Playwright_path: res.config.playwright.path || '',
          } : {},
          ...res.config.pyunit ? {
            pyunit_path: res.config.pyunit?.path || '',
          } : {},
          db_conn_type: res.config.conn_type || 'host',
          db_url: res.config.url || '',
          db_host: res.config.host || '127.0.0.1',
          db_port: res.config.port || '3306',
          db_database: res.config.database || 'playwright_ai_platform',
          db_username: res.config.username || 'root',
        })
        if (res.config.Playwright?.path) {
          const ua = navigator.userAgent.toLowerCase()
          if (ua.includes('linux')) setPlatform('linux')
          else if (ua.includes('win')) setPlatform('windows')
          else if (ua.includes('mac')) setPlatform('macos')
        }
      }
    } catch (e) {
      console.log('No saved DB config')
    } finally {
      setConfigLoaded(true)
    }
  }

  const handleSave = async (values) => {
    setLoading(true)
    try {
      // 保存到 localStorage（仅作草稿缓存）
      localStorage.setItem('Playwright_ai_config', JSON.stringify(values))

      // 同时{t('playwright.settings.saveConfig')}到后端（数据库 + OpenAI + Playwright）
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
            api_key: values.openai_key || '',
            base_url: values.openai_url || '',
            model: values.openai_model || '',
            timeout: values.openai_timeout || 120,
            model_type: values.openai_model_type || 'openai_compatible',
          },
          playwright: {
            path: values.playwright_path || values.Playwright_path || '',
          },
          pyunit: {
            path: values.pyunit_path || '',
          },
        })
        message.success(t('playwright.settings.saveSuccess'))
      } catch (e) {
        console.warn('Config save failed:', e)
        message.error(t('playwright.settings.saveFailed'))
      }
    } catch (error) {
      message.error(t('playwright.settings.saveFailed'))
    } finally {
      setLoading(false)
    }
  }

  const handleReset = () => {
    form.resetFields()
    setOpenaiTestResult(null)
    setPlaywrightTestResult(null)
    setPyunitTestResult(null)
    setDbTestResult(null)
    // 同时清除 localStorage
    localStorage.removeItem('Playwright_ai_config')
    localStorage.removeItem('Playwright_ai_settings_form')
    message.info(t('playwright.settings.resetDone'))
  }

  // 防抖保存表单值到 localStorage（排除密码字段）
  const saveTimerRef = useRef(null)
  const handleFormValuesChange = (_, allValues) => {
    // 过滤掉密码等敏感字段，不自动持久化
    const safeValues = {}
    const sensitiveKeys = ['openaiApiKey', 'PlaywrightPassword', 'db_password', 'password']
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
          localStorage.setItem('Playwright_ai_settings_form', JSON.stringify(safeValues))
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
      message.warning(t('playwright.settings.pleaseEnterApiKey'))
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
          message: res.message || t('playwright.settings.aiConnected'),
          description: `${t('playwright.settings.model')}: ${res.model}${res.response_preview ? ', ' + t('playwright.settings.response') + ': ' + res.response_preview.substring(0, 50) : ''}`,
          icon: <LikeOutlined style={{ color: '#52c41a' }} />
        })
      } else {
        notification.error({
          message: t('playwright.settings.openaiConnFailed'),
          description: res.error,
          duration: 5,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setOpenaiTestResult({
        success: false,
        connected: false,
        error: error.message || t('playwright.settings.networkRequestFailed')
      })
      notification.error({
        message: t('playwright.settings.testException'),
        description: error.message || t('playwright.settings.cannotConnectBackend'),
        duration: 5
      })
    } finally {
      setOpenaiTesting(false)
    }
  }

  // ==================== 2. Playwright 路径测试 ====================
  const handleTestPlaywright = async () => {
    const values = form.getFieldsValue(['Playwright_path'])

    if (!values.Playwright_path) {
      message.warning(t('playwright.settings.pleaseEnterPlaywrightPath'))
      return
    }

    setPlaywrightTesting(true)
    setPlaywrightTestResult(null)

    try {
      const res = await configApi.testPlaywright({
        playwright_path: values.playwright_path || values.Playwright_path
      })

      setPlaywrightTestResult(res)

      if (res.success && res.valid) {
        // 自动持久化 Playwright 路径
        configApi.savePlaywright({ path: res.path || values.playwright_path || values.Playwright_path }).catch(() => {})
        notification.success({
          message: t('playwright.settings.playwrightPathValid'),
          description: res.version,
          icon: <LikeOutlined style={{ color: '#52c41a' }} />
        })
      } else {
        notification.error({
          message: t('playwright.settings.playwrightPathInvalid'),
          description: res.error,
          duration: 8,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setPlaywrightTestResult({
        success: false,
        valid: false,
        error: error.message || t('playwright.settings.networkRequestFailed')
      })
      notification.error({
        message: t('playwright.settings.pathTestFailed'),
        description: error.message || t('playwright.settings.cannotConnectBackend'),
        duration: 5
      })
    } finally {
      setPlaywrightTesting(false)
    }
  }

  const handleTestPyunit = async () => {
    const values = form.getFieldsValue(['pyunit_path'])

    if (!values.pyunit_path) {
      message.warning(t('playwright.settings.pleaseEnterPyunitPath'))
      return
    }

    setPyunitTesting(true)
    setPyunitTestResult(null)

    try {
      const res = await configApi.testPyunit({
        pyunit_path: values.pyunit_path
      })

      setPyunitTestResult(res)

      if (res.success && res.valid) {
        configApi.savePyunit({ path: res.path || values.pyunit_path }).catch(() => {})
        notification.success({
          message: t('playwright.settings.pytestPathValid'),
          description: res.version,
          icon: <LikeOutlined style={{ color: '#52c41a' }} />
        })
      } else {
        notification.error({
          message: t('playwright.settings.pytestPathInvalid'),
          description: res.error,
          duration: 8,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setPyunitTestResult({
        success: false,
        valid: false,
        error: error.message || t('playwright.settings.networkRequestFailed')
      })
      notification.error({
        message: t('playwright.settings.pathTestFailed'),
        description: error.message || t('playwright.settings.cannotConnectBackend'),
        duration: 5
      })
    } finally {
      setPyunitTesting(false)
    }
  }

  // 平台切换时自动更新路径
  const handlePlatformChange = (e) => {
    const newPlatform = e.target.value
    setPlatform(newPlatform)

    const defaultPaths = {
      windows: 'C:\\tool\\apache-Playwright-5.6\\apache-Playwright-5.6\\bin\\Playwright.bat',
      linux: '/opt/Playwright/bin/Playwright',
      macos: '/usr/local/bin/Playwright'
    }

    form.setFieldsValue({ Playwright_path: defaultPaths[newPlatform] })
    setPlaywrightTestResult(null)
  }

  // ==================== 数据库连接测试 ====================
  const handleTestDatabase = async () => {
    const values = form.getFieldsValue([
      'db_conn_type', 'db_url', 'db_host', 'db_port', 'db_database', 'db_username', 'db_password'
    ])

    const connType = values.db_conn_type || dbConnType

    if (connType === 'url') {
      if (!values.db_url || !values.db_url.trim()) {
        message.warning(t('playwright.settings.pleaseEnterDbUrl'))
        return
      }
    } else {
      if (!values.db_host || !values.db_host.trim()) {
        message.warning(t('playwright.settings.pleaseEnterHost'))
        return
      }
      if (!values.db_database || !values.db_database.trim()) {
        message.warning(t('playwright.settings.pleaseEnterDbName'))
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
          message: t('playwright.settings.dbConnected'),
          description: (
            <div>
              <p><strong>{t("playwright.settings.mysqlVersion")}</strong>{res.server_info?.version}</p>
              <p><strong>{t("playwright.settings.responseTime")}</strong>{res.response_time}s</p>
              <p><strong>{t("playwright.settings.tableCount")}</strong>{res.server_info?.table_count}</p>
            </div>
          ),
          icon: <LikeOutlined style={{ color: '#52c41a' }} />,
          duration: 5
        })
        // 更新数据库列表
        if (res.server_info?.databases) {
          setDbList(res.server_info.databases)
        }
        // 如果保存成功，更新已{t('playwright.settings.saveConfig')}状态
        if (res.saved) {
          loadDbConfig()
        }
      } else {
        notification.error({
          message: t('playwright.settings.dbConnectFailed'),
          description: res.error,
          duration: 8,
          icon: <DislikeOutlined style={{ color: '#f5222d' }} />
        })
      }
    } catch (error) {
      setDbTestResult({
        success: false,
        connected: false,
        error: error.message || t('playwright.settings.networkRequestFailed')
      })
      notification.error({
        message: t('playwright.settings.testException'),
        description: error.message || t('playwright.settings.cannotConnectBackend'),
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
      message.warning(t('playwright.settings.pleaseEnterDbUrl'))
      return
    }
    if (connType === 'host' && (!values.db_host || !values.db_database)) {
      message.warning(t('playwright.settings.pleaseEnterHostDb'))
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
        message.success(t('playwright.settings.dbConfigSaved'))
        loadDbConfig()
      }
    } catch (error) {
      message.error(t('playwright.settings.saveFailed') + ': ' + error.message)
    }
  }

  // ==================== 3. 配置导出 ====================
  const handleExport = async () => {
    try {
      const res = await configApi.export()
      if (res.success) {
        const formValues = form.getFieldsValue()
        // 直接用后端返回的完整配置（来自 db_config.json），不再覆盖 openai/Playwright 字段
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
        message.success(t('playwright.settings.exportSuccess'))
      }
    } catch (error) {
      message.error(t('playwright.settings.exportFailed') + ': ' + error.message)
    }
  }

  const handleDownloadExport = () => {
    const blob = new Blob([exportData], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `Playwright-ai-config-${new Date().toISOString().slice(0, 10)}.json`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
    message.success(t('playwright.settings.configFileDownloaded'))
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
        message.error(t('playwright.settings.formatError'))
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
          Playwright_path: imported.Playwright?.path || '',
          auto_save: imported.advanced?.auto_save ?? true,
          debug_mode: imported.advanced?.debug_mode ?? false
        })

        if (imported.platform) {
          setPlatform(imported.platform)
        }

        // 保存到 localStorage
        localStorage.setItem('Playwright_ai_config', JSON.stringify(form.getFieldsValue()))

        setImportModalVisible(false)
        message.success(t('playwright.settings.importSuccess'))
      }
    } catch (error) {
      message.error(t('playwright.settings.importFailed') + ': ' + error.message)
    }
  }

  const handleImportFile = (file) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      setImportData(e.target.result)
      message.success(t('playwright.settings.fileReadSuccess'))
    }
    reader.onerror = () => {
      message.error(t('playwright.settings.fileReadFailed'))
    }
    reader.readAsText(file)
    return false
  }

  if (!configLoaded) {
    return <Spin tip={t("common.loading")} style={{ width: '100%', marginTop: 100 }} />
  }

  return (
    <div className="fade-in">
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={16}>
          <Card
            title={
              <Space>
                <SettingOutlined />
                <span>{t("playwright.settings.title")}</span>
              </Space>
            }
            extra={
              <Space>
                <Button icon={<ExportOutlined />} onClick={handleExport}>
                  {t('playwright.settings.exportConfig')}
                </Button>
                <Button icon={<ImportOutlined />} onClick={handleImport}>
                  {t('playwright.settings.importConfig')}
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
                Playwright_path: 'C:\\tool\\apache-Playwright-5.6\\apache-Playwright-5.6\\bin\\Playwright.bat',
                pyunit_path: '/usr/local/bin/pytest',
                openai_key: '',
                openai_model: 'deepseek-v4-pro',
                openai_timeout: 120,
                openai_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
                openai_model_type: 'openai_compatible',
                auto_save: true,
                debug_mode: false
              }}
            >
              {/* ==================== AI 模型配置 ==================== */}
              <Divider orientation="left">
                <Space>
                  <CloudOutlined />
                  <span>{t("playwright.settings.aiModelConfig")}</span>
                </Space>
              </Divider>

              <Form.Item
                label={t("playwright.settings.modelType")}
                name="openai_model_type"
                extra={t("playwright.settings.modelTypeExtra")}
              >
                <Select placeholder={t("playwright.settings.selectModelType")} onChange={(value) => {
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
                <Select.Option value="openai_compatible">{t("playwright.settings.optionOpenAI")}</Select.Option>
                <Select.Option value="dashscope">{t("playwright.settings.optionDashScope")}</Select.Option>
                <Select.Option value="ollama">{t("playwright.settings.optionOllama")}</Select.Option>
                <Select.Option value="qianfan">{t("playwright.settings.optionQianfan")}</Select.Option>
                <Select.Option value="zhipu">{t("playwright.settings.optionZhipu")}</Select.Option>
              </Select>
              </Form.Item>

              <Form.Item
                label="API Key"
                name="openai_key"
                rules={[{ required: true, message: t('playwright.settings.pleaseEnterApiKey') }]}
                extra={t("playwright.settings.apiKeyExtra")}
              >
                <Input.Password
                  prefix={<KeyOutlined />}
                  placeholder="sk-..."
                />
              </Form.Item>

              <Form.Item
                label={t("playwright.settings.apiUrl")}
                name="openai_url"
                extra={t("playwright.settings.apiUrlExtra")}
              >
                <Input
                  prefix={<LinkOutlined />}
                  placeholder="https://dashscope.aliyuncs.com/..."
                />
              </Form.Item>

              <Form.Item
                label={t("playwright.settings.modelName")}
                name="openai_model"
                extra={t("playwright.settings.modelNameExtra")}
              >
                <Input
                  prefix={<ApiOutlined />}
                  placeholder="deepseek-v4-pro"
                />
              </Form.Item>

              <Form.Item
                label={t("playwright.settings.timeout")}
                name="openai_timeout"
                extra={t("playwright.settings.timeoutExtra")}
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
                      <span>{t("playwright.settings.connectionTest")}</span>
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
                      {openaiTesting ? t('playwright.settings.testing') : t('playwright.settings.testAIConn')}
                    </Button>

                    {openaiTestResult && (
                      <Alert
                        message={openaiTestResult.connected ? t('playwright.settings.aiConnected') : t('playwright.settings.openaiConnFailed')}
                        description={
                          <div>
                            {openaiTestResult.connected ? (
                              <div>
                                <p><Text strong>{t("playwright.settings.modelLabel")}</Text>{openaiTestResult.model}</p>
                                <p><Text strong>{t("playwright.settings.responseTimeLabel")}</Text>{(openaiTestResult.response_time * 1000).toFixed(0)} ms</p>
                              </div>
                            ) : (
                              <div>
                                <p><Text strong type="danger">{t("playwright.settings.errorType")}</Text>{openaiTestResult.error_type}</p>
                                <p><Text strong type="danger">{t("playwright.settings.errorMsg")}</Text>{openaiTestResult.error}</p>
                                {openaiTestResult.status_code && (
                                  <p><Text strong>{t("playwright.settings.httpStatusCode")}</Text>{openaiTestResult.status_code}</p>
                                )}
                                {openaiTestResult.details && (
                                  <details>
                                    <summary>{t("playwright.settings.viewDetailResponse")}</summary>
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

              {/* ==================== Playwright 配置 ==================== */}
              <Divider orientation="left">
                <Space>
                  <ToolOutlined />
                  <span>{t("playwright.settings.playwrightConfig")}</span>
                </Space>
              </Divider>

              <Form.Item label={t("playwright.settings.osPlatform")}>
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
                label={t("playwright.settings.playwrightPath")}
                name="Playwright_path"
                rules={[{ required: true, message: t('playwright.settings.pleaseEnterPlaywrightPath') }]}
                extra={
                  <div>
                    <p>{t("playwright.settings.winPathExample")}</p>
                    <p>{t("playwright.settings.linuxPathExample")}</p>
                    <p>{t("playwright.settings.macPathExample")}</p>
                  </div>
                }
              >
                <Input
                  prefix={<ToolOutlined />}
                  placeholder={
                    platform === 'windows' 
                      ? 'C:\\tool\\apache-Playwright-5.6\\bin\\Playwright.bat'
                      : platform === 'linux'
                        ? '/opt/Playwright/bin/Playwright'
                        : '/usr/local/bin/Playwright'
                  }
                />
              </Form.Item>

              <Form.Item shouldUpdate noStyle>
                {() => {
                  const path = form.getFieldValue('Playwright_path')
                  return path ? <Text type="secondary" style={{ fontSize: 12, marginLeft: 4 }}>当前路径：{path}</Text> : null
                }}
              </Form.Item>

              {/* Playwright 路径测试 */}
              <Form.Item>
                <Card
                  size="small"
                  title={
                    <Space>
                      <ExperimentOutlined />
                      <span>{t("playwright.settings.pathValidation")}</span>
                    </Space>
                  }
                  style={{ background: '#fafafa' }}
                >
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Button
                      type="primary"
                      icon={PlaywrightTesting ? <Spin size="small" /> : <ToolOutlined />}
                      onClick={handleTestPlaywright}
                      loading={PlaywrightTesting}
                      block
                    >
                      {PlaywrightTesting ? t('playwright.settings.validating') : t('playwright.settings.validatePath')}
                    </Button>

                    {PlaywrightTestResult && (
                      <Alert
                        message={PlaywrightTestResult.valid ? t('playwright.settings.playwrightPathValid') : t('playwright.settings.playwrightPathInvalid')}
                        description={
                          <div>
                            {PlaywrightTestResult.valid ? (
                              <div>
                                <p><Text strong>{t("playwright.settings.versionLabel")}</Text>{PlaywrightTestResult.version}</p>
                                <p><Text strong>{t("playwright.settings.pathLabel")}</Text><Text copyable>{PlaywrightTestResult.path}</Text></p>
                              </div>
                            ) : (
                              <div>
                                <p><Text strong type="danger">{t("playwright.settings.errorType")}</Text>{PlaywrightTestResult.error_type}</p>
                                <p><Text strong type="danger">{t("playwright.settings.errorMsg")}</Text>{PlaywrightTestResult.error}</p>

                                {PlaywrightTestResult.fix_command && (
                                  <Alert
                                    message={t("playwright.settings.fixSuggestion")}
                                    description={
                                      <div>
                                        <p>{t("playwright.settings.fixPermissionHint")}</p>
                                        <pre style={{ background: '#f5f5f5', padding: 8, marginTop: 8 }}>
                                          {PlaywrightTestResult.fix_command}
                                        </pre>
                                      </div>
                                    }
                                    type="warning"
                                    showIcon
                                    style={{ marginTop: 12 }}
                                  />
                                )}

                                {PlaywrightTestResult.suggestions && (
                                  <div style={{ marginTop: 12 }}>
                                    <Text strong>{t("playwright.settings.suggestion")}</Text>
                                    <List
                                      size="small"
                                      dataSource={PlaywrightTestResult.suggestions}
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
                        type={PlaywrightTestResult.valid ? 'success' : 'error'}
                        showIcon={false}
                      />
                    )}
                  </Space>
                </Card>
              </Form.Item>

              {/* ==================== Pytest 配置 ==================== */}
              <Divider orientation="left">
                <Space>
                  <ToolOutlined />
                  <span>{t("playwright.settings.pytestConfig")}</span>
                </Space>
              </Divider>

              <Form.Item
                label={t("playwright.settings.pytestPath")}
                name="pyunit_path"
                extra={
                  <div>
                    <p>{t("playwright.settings.linuxPytestExample")}</p>
                    <p>{t("playwright.settings.winPytestExample")}</p>
                    <p>{t("playwright.settings.containerPytestExample")}</p>
                  </div>
                }
              >
                <Input
                  prefix={<ToolOutlined />}
                  placeholder="/usr/local/bin/pytest"
                />
              </Form.Item>

              {/* Pytest 路径测试 */}
              <Form.Item>
                <Card
                  size="small"
                  title={
                    <Space>
                      <ExperimentOutlined />
                      <span>{t("playwright.settings.pathValidation")}</span>
                    </Space>
                  }
                  style={{ background: '#fafafa' }}
                >
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Button
                      type="primary"
                      icon={PyunitTesting ? <Spin size="small" /> : <ToolOutlined />}
                      onClick={handleTestPyunit}
                      loading={PyunitTesting}
                      block
                    >
                      {PyunitTesting ? t('playwright.settings.validating') : t('playwright.settings.validatePytestPath')}
                    </Button>

                    {PyunitTestResult && (
                      <Alert
                        message={PyunitTestResult.valid ? t('playwright.settings.pytestPathValid') : t('playwright.settings.pytestPathInvalid')}
                        description={
                          <div>
                            {PyunitTestResult.valid ? (
                              <div>
                                <p><Text strong>{t("playwright.settings.versionLabel")}</Text>{PyunitTestResult.version}</p>
                                <p><Text strong>{t("playwright.settings.pathLabel")}</Text><Text copyable>{PyunitTestResult.path}</Text></p>
                              </div>
                            ) : (
                              <div>
                                <p><Text strong type="danger">{t("playwright.settings.errorType")}</Text>{PyunitTestResult.error_type}</p>
                                <p><Text strong type="danger">{t("playwright.settings.errorMsg")}</Text>{PyunitTestResult.error}</p>

                                {PyunitTestResult.suggestions && (
                                  <div style={{ marginTop: 12 }}>
                                    <Text strong>{t("playwright.settings.suggestion")}</Text>
                                    <List
                                      size="small"
                                      dataSource={PyunitTestResult.suggestions}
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
                        type={PyunitTestResult.valid ? 'success' : 'error'}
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
                  <span>{t("playwright.settings.dbConfig")}</span>
                </Space>
              </Divider>

              {/* 连接方式选择 */}
              <Form.Item label={t("playwright.settings.connType")}>
                <Radio.Group
                  value={dbConnType}
                  onChange={(e) => {
                    setDbConnType(e.target.value)
                    form.setFieldsValue({
                      db_conn_type: e.target.value,
                      db_host: '127.0.0.1',
                      db_port: '3306',
                      db_database: 'playwright_ai_platform'
                    })
                    setDbTestResult(null)
                  }}
                >
                  <Radio.Button value="host">
                    <Space>{t("playwright.settings.hostMode")}</Space>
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
                    rules={[{ required: true, message: t('playwright.settings.pleaseEnterDbUrl') }]}
                    extra={t("playwright.settings.dbUrlExtra")}
                  >
                    <Input
                      prefix={<LinkOutlined />}
                      placeholder="jdbc:mysql://127.0.0.1:3306/ylsh"
                      style={{ fontFamily: 'monospace' }}
                    />
                  </Form.Item>
                  <Row gutter={12}>
                    <Col span={16}>
                      <Form.Item label={t("playwright.settings.dbHost")} name="db_host">
                        <Input placeholder="127.0.0.1" disabled />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label={t("playwright.settings.dbPort")} name="db_port">
                        <Input placeholder="3306" disabled />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Form.Item label={t("playwright.settings.dbDatabase")} name="db_database">
                    <Input placeholder="ylsh" disabled />
                  </Form.Item>
                </>
              ) : (
                // 主机连接方式
                <>
                  <Form.Item
                    label="URL"
                    name="db_url"
                    extra={t("playwright.settings.dbUrlAutoHint")}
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
                        label={t("playwright.settings.dbHost")}
                        name="db_host"
                        rules={[{ required: true, message: t('playwright.settings.pleaseEnterHost') }]}
                      >
                        <Input placeholder="127.0.0.1" />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label={t("playwright.settings.dbPort")} name="db_port">
                        <Input placeholder="3306" />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Form.Item
                    label={t("playwright.settings.dbDatabase")}
                    name="db_database"
                    rules={[{ required: true, message: t('playwright.settings.pleaseEnterDbName') }]}
                    extra={
                      <Space>
                        <Checkbox
                          checked={showAllDbs}
                          onChange={(e) => setShowAllDbs(e.target.checked)}
                        >
                          {t('playwright.settings.showAllDbs')}
                        </Checkbox>
                        {dbList.length > 0 && showAllDbs && (
                          <Select
                            style={{ width: 200 }}
                            placeholder={t("playwright.settings.selectExistingDb")}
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
                title={t("playwright.settings.authTitle")}
                style={{ background: '#fafafa', marginBottom: 16 }}
              >
                <Form.Item
                  label={t("playwright.settings.dbUsername")}
                  name="db_username"
                  initialValue="root"
                >
                  <Input placeholder="root" />
                </Form.Item>
                <Form.Item
                  label={t("playwright.settings.dbPassword")}
                  name="db_password"
                  extra={
                    <Checkbox
                      checked={dbSavePassword}
                      onChange={(e) => setDbSavePassword(e.target.checked)}
                    >
                      {t('playwright.settings.savePasswordHint')}
                    </Checkbox>
                  }
                >
                  <Input.Password placeholder={t("playwright.settings.dbPassword")} />
                </Form.Item>
              </Card>

              {/* 已保存的配置提示 */}
              {dbSavedConfig && (
                <Alert
                  message={t('playwright.settings.savedConfig', { host: dbSavedConfig.host || '', port: dbSavedConfig.port || '', database: dbSavedConfig.database || '' })}
                  description={
                    <Space>
                      <Tag color="blue">{dbSavedConfig.conn_type === 'url' ? t('playwright.settings.urlConn') : t('playwright.settings.hostConn')}</Tag>
                      <Tag color="green">{dbSavedConfig.username || 'root'}</Tag>
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        {t('playwright.settings.savedAt')} {dbSavedConfig.saved_at ? new Date(dbSavedConfig.saved_at).toLocaleString() : '-'}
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
                      <span>{t("playwright.settings.connTestAndSave")}</span>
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
                        {dbTesting ? t('playwright.settings.dbTesting') : t('playwright.settings.testDbConn')}
                      </Button>
                      <Button
                        icon={<SaveOutlined />}
                        onClick={handleSaveDbConfig}
                      >
                        {t('playwright.settings.saveOnly')}
                      </Button>
                    </Space>

                    {dbTestResult && (
                      <Alert
                        message={dbTestResult.connected ? t('playwright.settings.dbConnected') : t('playwright.settings.dbConnectFailed')}
                        description={
                          <div>
                            {dbTestResult.connected ? (
                              <div>
                                <Row gutter={[16, 8]}>
                                  <Col span={12}><Text strong>{t("playwright.settings.mysqlVersion")}</Text>{dbTestResult.server_info?.version}</Col>
                                  <Col span={12}><Text strong>{t("playwright.settings.responseTime")}</Text>{dbTestResult.response_time}s</Col>
                                  <Col span={12}><Text strong>{t("playwright.settings.tableCount")}</Text>{dbTestResult.server_info?.table_count}</Col>
                                  <Col span={12}><Text strong>{t("playwright.settings.isSaved")}</Text>{dbTestResult.saved ? t("playwright.settings.yes") : t("playwright.settings.no")}</Col>
                                </Row>
                                {dbTestResult.server_info?.tables?.length > 0 && (
                                  <div style={{ marginTop: 8 }}>
                                    <Text strong>{t("playwright.settings.tableList")}</Text>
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
                                <p><Text strong type="danger">{t("playwright.settings.errorType")}</Text>{dbTestResult.error_type}</p>
                                <p><Text strong type="danger">{t("playwright.settings.errorMsg")}</Text>{dbTestResult.error}</p>
                                {dbTestResult.error_code && (
                                  <p><Text strong>{t("playwright.settings.errorCode")}</Text>{dbTestResult.error_code}</p>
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
              <Divider orientation="left">⚙️ {t("playwright.settings.advancedOptions")}</Divider>

              <Form.Item
                label={t("playwright.settings.autoSaveReport")}
                name="auto_save"
                valuePropName="checked"
              >
                <Switch />
              </Form.Item>

              <Form.Item
                label={t("playwright.settings.debugMode")}
                name="debug_mode"
                valuePropName="checked"
                extra={t("playwright.settings.debugModeExtra")}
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
                    {t('playwright.settings.saveConfig')}
                  </Button>
                  <Button
                    icon={<ReloadOutlined />}
                    onClick={handleReset}
                  >
                    {t('playwright.settings.reset')}
                  </Button>
                </Space>
              </Form.Item>
            </Form>
          </Card>
        </Col>

        <Col xs={24} lg={8}>
          <Card title={<><BarChartOutlined /> {t("playwright.settings.systemInfo")}</>} bordered={false}>
            <Descriptions column={1} size="small">
              <Descriptions.Item label={t("playwright.settings.backendFramework")}>
                <Tag color="blue">Flask {systemInfo.flask}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t("playwright.settings.pythonVersion")}>
                <Tag color="green">{systemInfo.python}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t("playwright.settings.frontendFramework")}>
                <Tag color="cyan">React {systemInfo.react}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t("playwright.settings.uiComponents")}>
                <Tag color="purple">Ant Design {systemInfo.antd}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label={t("playwright.settings.currentPlatform")}>
                <Tag color="orange">
                  {platform === 'windows' ? <WindowsOutlined /> : platform === 'linux' ? <LinuxOutlined /> : <ToolOutlined />}
                  {' '}{platform.toUpperCase()}
                </Tag>
              </Descriptions.Item>
            </Descriptions>

            <Divider />

            <Alert
              message={t("playwright.settings.systemStatus")}
              description={
                <Space direction="vertical">
                  <Text><CheckCircleOutlined style={{ color: '#52c41a' }} /> {t("playwright.settings.backendRunning")}</Text>
                  <Text><CheckCircleOutlined style={{ color: '#52c41a' }} /> {t("playwright.settings.aiConnected")}</Text>
                  <Text><CheckCircleOutlined style={{ color: '#52c41a' }} /> {t("playwright.settings.fileStorageNormal")}</Text>
                </Space>
              }
              type="success"
              showIcon={false}
            />

            <Divider />

            <div style={{ textAlign: 'center', color: '#8c8c8c', fontSize: 12 }}>
              <p>Playwright AI Test Platform v1.0.0</p>
              <p>© 2026 All Rights Reserved</p>
            </div>
          </Card>
        </Col>
      </Row>

      {/* ==================== {t('playwright.settings.exportConfig')}模态框 ==================== */}
      <Modal
        title="📤 {t('playwright.settings.exportConfig')}"
        open={exportModalVisible}
        onCancel={() => setExportModalVisible(false)}
        width={700}
        footer={[
          <Button key="close" onClick={() => setExportModalVisible(false)}>
            {t('playwright.settings.close')}
          </Button>,
          <Button
            key="copy"
            onClick={() => {
              navigator.clipboard.writeText(exportData)
              message.success(t('playwright.settings.copiedToClipboard'))
            }}
          >
            {t('playwright.settings.copyToClipboard')}
          </Button>,
          <Button
            key="download"
            type="primary"
            icon={<DownloadOutlined />}
            onClick={handleDownloadExport}
          >
            {t('playwright.settings.downloadJson')}
          </Button>
        ]}
      >
        <Alert
          message={t("playwright.settings.exportNotes")}
          description={t("playwright.settings.exportDescription")}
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

      {/* ==================== {t('playwright.settings.importConfig')}模态框 ==================== */}
      <Modal
        title="📥 {t('playwright.settings.importConfig')}"
        open={importModalVisible}
        onCancel={() => setImportModalVisible(false)}
        width={700}
        footer={[
          <Button key="close" onClick={() => setImportModalVisible(false)}>
            {t('playwright.settings.cancel')}
          </Button>,
          <Button
            key="import"
            type="primary"
            icon={<ImportOutlined />}
            onClick={handleImportSubmit}
            disabled={!importData.trim()}
          >
            {t('playwright.settings.confirmImport')}
          </Button>
        ]}
      >
        <Space direction="vertical" style={{ width: '100%' }} size="large">
          <Alert
            message={t("playwright.settings.importNotes")}
            description={t("playwright.settings.importDescription")}
            type="warning"
            showIcon
          />

          <Upload
            accept=".json"
            showUploadList={false}
            beforeUpload={handleImportFile}
          >
            <Button icon={<UploadOutlined />}>{t("playwright.settings.uploadConfigFile")}</Button>
          </Upload>

          <TextArea
            rows={12}
            placeholder={t("playwright.settings.pasteJsonConfig")}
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
