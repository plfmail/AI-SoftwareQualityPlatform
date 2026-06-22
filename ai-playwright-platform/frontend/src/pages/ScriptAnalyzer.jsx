import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Card, Input, Button, Tabs, message, Spin, Alert, Space,
  Typography, Divider, Tag, Upload
} from 'antd'
import {
  BugOutlined, SecurityScanOutlined, CodeOutlined,
  UploadOutlined, FileTextOutlined, RobotOutlined
} from '@ant-design/icons'
import { analyzeApi, scriptApi } from '../services/api'

const { TextArea } = Input
const { TabPane } = Tabs
const { Title, Text } = Typography

function ScriptAnalyzer() {
  const { t } = useTranslation()
  const [scriptId, setScriptId] = useState('')
  const [codeContent, setCodeContent] = useState('')
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisResult, setAnalysisResult] = useState('')
  const [securityResult, setSecurityResult] = useState('')
  const [codeResult, setCodeResult] = useState('')
  const [scripts, setScripts] = useState([])

  const handleScriptAnalysis = async () => {
    if (!scriptId) {
      message.warning(t('playwright.analyzer.pleaseEnterScriptId'))
      return
    }
    setAnalyzing(true)
    try {
      const res = await analyzeApi.script({ script_id: scriptId })
      if (res.success) {
        setAnalysisResult(res.analysis)
        message.success(t('playwright.analyzer.analysisComplete'))
      } else {
        message.error(res.error)
      }
    } catch (error) {
      message.error(t('playwright.analyzer.analysisFailed') + error.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const handleSecurityAnalysis = async () => {
    if (!codeContent) {
      message.warning(t('playwright.analyzer.pleaseEnterCode'))
      return
    }
    setAnalyzing(true)
    try {
      const res = await analyzeApi.security({ code: codeContent })
      if (res.success) {
        setSecurityResult(res.security_report)
        message.success(t('playwright.analyzer.securityAnalysisComplete'))
      } else {
        message.error(res.error)
      }
    } catch (error) {
      message.error(t('playwright.analyzer.analysisFailed') + error.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const handleCodeAnalysis = async () => {
    if (!codeContent) {
      message.warning(t('playwright.analyzer.pleaseEnterCode'))
      return
    }
    setAnalyzing(true)
    try {
      const res = await analyzeApi.code({ code: codeContent, language: 'python' })
      if (res.success) {
        setCodeResult(res.analysis)
        message.success(t('playwright.analyzer.codeAnalysisComplete'))
      } else {
        message.error(res.error)
      }
    } catch (error) {
      message.error(t('playwright.analyzer.analysisFailed') + error.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const handleFileUpload = (info) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      setCodeContent(e.target.result)
      message.success(t('playwright.analyzer.fileReadSuccess'))
    }
    reader.readAsText(info.file.originFileObj)
  }

  return (
    <div className="fade-in">
      <Tabs defaultActiveKey="script">
        <TabPane
          tab={<span><BugOutlined /> {t('playwright.analyzer.playwrightScriptAnalyze')}</span>}
          key="script"
        >
          <Card title={<Space><BugOutlined style={{color:'#1890ff'}} /> {t('playwright.analyzer.playwrightScriptAnalyze')}</Space>} bordered={false}>
            <Space direction="vertical" style={{ width: '100%' }} size="large">
              <div>
                <Text strong>{t('playwright.analyzer.scriptId')}</Text>
                <TextArea
                  rows={2}
                  placeholder={t('playwright.analyzer.enterScriptIdHint')}
                  value={scriptId}
                  onChange={(e) => setScriptId(e.target.value)}
                  style={{ marginTop: 8 }}
                />
              </div>
              <Button
                type="primary"
                icon={<RobotOutlined />}
                onClick={handleScriptAnalysis}
                loading={analyzing}
              >
                {t('playwright.analyzer.analyzeScript')}
              </Button>

              {analysisResult && (
                <div style={{
                  background: '#f6ffed',
                  border: '1px solid #b7eb8f',
                  borderRadius: 8,
                  padding: 20,
                  marginTop: 16
                }}>
                  <Title level={4}>{t('playwright.analyzer.analysisResult')}</Title>
                  <Divider />
                  <pre style={{
                    margin: 0,
                    whiteSpace: 'pre-wrap',
                    wordWrap: 'break-word',
                    fontFamily: 'inherit',
                    lineHeight: 1.8
                  }}>
                    {analysisResult}
                  </pre>
                </div>
              )}
            </Space>
          </Card>
        </TabPane>

        <TabPane
          tab={<span><SecurityScanOutlined /> {t('playwright.analyzer.pyunitSecurityAnalyze')}</span>}
          key="security"
        >
          <Card title={<Space><SecurityScanOutlined style={{color:'#ff4d4f'}} /> {t('playwright.analyzer.securityScan')}</Space>} bordered={false}>
            <Space direction="vertical" style={{ width: '100%' }} size="large">
              <div>
                <Text strong>{t('playwright.analyzer.codeContent')}</Text>
                <div style={{ marginTop: 8, marginBottom: 8 }}>
                  <Upload
                    accept=".py,.js,.java,.xml,.jmx"
                    showUploadList={false}
                    beforeUpload={() => false}
                    onChange={handleFileUpload}
                  >
                    <Button icon={<UploadOutlined />}>{t('playwright.analyzer.uploadCodeFile')}</Button>
                  </Upload>
                </div>
                <TextArea
                  rows={10}
                  placeholder={t('playwright.analyzer.pasteCodeHint')}
                  value={codeContent}
                  onChange={(e) => setCodeContent(e.target.value)}
                />
              </div>
              <Button
                type="primary"
                danger
                icon={<SecurityScanOutlined />}
                onClick={handleSecurityAnalysis}
                loading={analyzing}
              >
                {t('playwright.analyzer.securityScan')}
              </Button>

              {securityResult && (
                <Alert
                  message={t("playwright.analyzer.securityReportTitle")}
                  description={
                    <pre style={{
                      margin: 0,
                      whiteSpace: 'pre-wrap',
                      wordWrap: 'break-word',
                      fontFamily: 'inherit',
                      background: 'transparent',
                      border: 'none',
                      padding: 0
                    }}>
                      {securityResult}
                    </pre>
                  }
                  type="warning"
                  showIcon
                  style={{ marginTop: 16 }}
                />
              )}
            </Space>
          </Card>
        </TabPane>

        <TabPane
          tab={<span><CodeOutlined /> {t('playwright.analyzer.codeAnalysis')}</span>}
          key="code"
        >
          <Card title={<Space><CodeOutlined style={{color:'#1890ff'}} /> {t('playwright.analyzer.codeAnalysis')}</Space>} bordered={false}>
            <Space direction="vertical" style={{ width: '100%' }} size="large">
              <div>
                <Text strong>{t('playwright.analyzer.codeContent')}</Text>
                <TextArea
                  rows={10}
                  placeholder={t('playwright.analyzer.pasteCodeHint')}
                  value={codeContent}
                  onChange={(e) => setCodeContent(e.target.value)}
                  style={{ marginTop: 8 }}
                />
              </div>
              <Button
                type="primary"
                icon={<CodeOutlined />}
                onClick={handleCodeAnalysis}
                loading={analyzing}
              >
                {t('playwright.analyzer.codeAnalysis')}
              </Button>

              {codeResult && (
                <div style={{
                  background: '#e6f7ff',
                  border: '1px solid #91d5ff',
                  borderRadius: 8,
                  padding: 20,
                  marginTop: 16
                }}>
                  <Title level={4}>{t('playwright.analyzer.analysisResult')}</Title>
                  <Divider />
                  <pre style={{
                    margin: 0,
                    whiteSpace: 'pre-wrap',
                    wordWrap: 'break-word',
                    fontFamily: 'inherit',
                    lineHeight: 1.8
                  }}>
                    {codeResult}
                  </pre>
                </div>
              )}
            </Space>
          </Card>
        </TabPane>
      </Tabs>
    </div>
  )
}

export default ScriptAnalyzer
