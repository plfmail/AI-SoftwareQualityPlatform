import React, { useState, useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { flushSync } from 'react-dom'
import {
  Row, Col, Card, Input, Button, Steps, Spin, Alert, Tag, Progress,
  Table, Modal, message, Empty, Tabs, Tooltip, Space, Divider, Typography,
  Popconfirm, Upload, Select, Switch, Radio, List
} from 'antd'
import {
  RobotOutlined, PlayCircleOutlined, FileTextOutlined,
  DownloadOutlined, EyeOutlined, LoadingOutlined,
  CheckCircleOutlined, CloseCircleOutlined, ThunderboltOutlined,
  CodeOutlined, DatabaseOutlined, StopOutlined, ApiOutlined,
  ImportOutlined, ExportOutlined, DeleteOutlined,
  SearchOutlined, UploadOutlined, ReloadOutlined,
  SwapOutlined, ArrowRightOutlined,
  SearchOutlined as SearchIcon,
  BarChartOutlined, FileSearchOutlined, FileZipOutlined,
  RocketOutlined, InfoCircleOutlined, PlusOutlined, MessageOutlined, HistoryOutlined
} from '@ant-design/icons'
import { scriptApi, executeApi, reportApi, nmapApi, promptApi } from '../services/api'
import BatchExecutePanel from '../components/BatchExecutePanel'
import ChatPanel from '../components/ChatPanel'
import BatchHistoryPanel from '../components/BatchHistoryPanel'
import io from 'socket.io-client'
import dayjs from 'dayjs'

const { TextArea } = Input
const { Step } = Steps
const { TabPane } = Tabs
const { Title, Text } = Typography

const loadFormState = () => {
  const s = {}
  const keys = ['generating','genStage','requirement','scriptName','generatedScript','searchKeyword','testName','currentTest','testStatus','executing','selectedScript','nmapRequirement','nmapScriptName','nmapGenerated','nmapTarget','nmapExecutionId','nmapExecuting','nmapExecStatus']
  keys.forEach(k => { try { const v = localStorage.getItem(`jmeter_ai_${k}`); if (v) s[k] = JSON.parse(v) } catch {} })
  return s
}

const getStatusConfig = (t) => ({
  pending: { color: 'default', text: t('testlab.statusPending'), icon: <LoadingOutlined /> },
  validating: { color: 'processing', text: t('testlab.statusValidating'), icon: <LoadingOutlined spin /> },
  running: { color: 'processing', text: t('testlab.statusRunning'), icon: <LoadingOutlined spin /> },
  analyzing: { color: 'warning', text: t('testlab.statusAnalyzing'), icon: <LoadingOutlined spin /> },
  reporting: { color: 'warning', text: t('testlab.statusReporting'), icon: <LoadingOutlined spin /> },
  completed: { color: 'success', text: t('testlab.statusCompleted'), icon: <CheckCircleOutlined /> },
  failed: { color: 'error', text: t('testlab.statusFailed'), icon: <CloseCircleOutlined /> },
  stopped: { color: 'warning', text: t('testlab.statusStopped'), icon: <StopOutlined /> },
  stalled: { color: 'error', text: t('testlab.statusStalled'), icon: <CloseCircleOutlined /> }
})

function TestLab() {
  const { t } = useTranslation()
  const savedState = useRef(loadFormState()).current

  const saveForm = (data) => {
    Object.entries(data).forEach(([k, v]) => {
      if (v !== undefined) try { localStorage.setItem(`jmeter_ai_${k}`, JSON.stringify(v)) } catch {}
    })
  }

  const [requirement, setRequirement] = useState(savedState.requirement || '')
  const [reqTableData, setReqTableData] = useState([])
  const [scriptDescription, setScriptDescription] = useState('')
  const [reqTableVisible, setReqTableVisible] = useState(false)
  const [scriptName, setScriptName] = useState(savedState.scriptName || '')
  const [generating, setGenerating] = useState(false)
  const [genStage, setGenStage] = useState('idle')
  const [streamContent, setStreamContent] = useState('')
  const [generatedScript, setGeneratedScript] = useState(savedState.generatedScript || null)
  const [scripts, setScripts] = useState([])
  const [searchKeyword, setSearchKeyword] = useState(savedState.searchKeyword || '')
  const [importModalVisible, setImportModalVisible] = useState(false)
  const [importContent, setImportContent] = useState('')
  const [importing, setImporting] = useState(false)
  const [deletingId, setDeletingId] = useState(null)
  const [testName, setTestName] = useState(savedState.testName || '')
  const [executing, setExecuting] = useState(savedState.executing || false)
  const [currentTest, setCurrentTest] = useState(savedState.currentTest || null)
  const [testStatus, setTestStatus] = useState(savedState.testStatus || null)
  const [scriptModalVisible, setScriptModalVisible] = useState(false)
  const [selectedScript, setSelectedScript] = useState(savedState.selectedScript || null)
  const [reportModalVisible, setReportModalVisible] = useState(false)
  const [reportContent, setReportContent] = useState('')
  const [selectedRowKeys, setSelectedRowKeys] = useState([])
  const [testNameImportVisible, setTestNameImportVisible] = useState(false)
  const [testNameSelectedKeys, setTestNameSelectedKeys] = useState([])
  const socketRef = useRef(null)
  const abortControllerRef = useRef(null)
  const searchKeywordRef = useRef(searchKeyword)

  const [jmeterPrompts, setJmeterPrompts] = useState([])
  const [jmeterPromptId, setJmeterPromptId] = useState(null)
  const [useBuiltinPrompt, setUseBuiltinPrompt] = useState(true)
  const [jmeterPromptCategory, setJmeterPromptCategory] = useState('')
  const [nmapUseBuiltinPrompt, setNmapUseBuiltinPrompt] = useState(true)
  const [promptContent, setPromptContent] = useState('')
  const [promptModalVisible, setPromptModalVisible] = useState(false)
  const [nmapPrompts, setNmapPrompts] = useState([])
  const [nmapPromptId, setNmapPromptId] = useState(null)
  const [nmapPromptCategory, setNmapPromptCategory] = useState('')
  const [nmapApiPrompts, setNmapApiPrompts] = useState([])
  const [nmapApiPromptId, setNmapApiPromptId] = useState(null)
  const [nmapApiUseBuiltinPrompt, setNmapApiUseBuiltinPrompt] = useState(true)
  const [nmapApiPromptCategory, setNmapApiPromptCategory] = useState('')

  const [nmapRequirement, setNmapRequirement] = useState(savedState.nmapRequirement || '')
  const [nmapScriptName, setNmapScriptName] = useState(savedState.nmapScriptName || '')
  const [nmapScriptDescription, setNmapScriptDescription] = useState('')
  const [nmapGenerating, setNmapGenerating] = useState(false)
  const [nmapGenStage, setNmapGenStage] = useState('idle')
  const [nmapGenerated, setNmapGenerated] = useState(savedState.nmapGenerated ? (Array.isArray(savedState.nmapGenerated) ? savedState.nmapGenerated : [savedState.nmapGenerated]) : [])
  const [nmapScripts, setNmapScripts] = useState([])
  const [nmapExecuting, setNmapExecuting] = useState(savedState.nmapExecutionId ? savedState.nmapExecuting : false)
  const [nmapExecStatus, setNmapExecStatus] = useState(savedState.nmapExecutionId ? savedState.nmapExecStatus : null)
  // 用 ref 存储 executionId，避免 Vite DCE；维护 localStorage 同步保证 reload 后能恢复轮询链
  const nmapExecIdRef = useRef(savedState.nmapExecutionId || null)
  const syncNmapExecId = (val) => {
    nmapExecIdRef.current = val
    localStorage.setItem('jmeter_ai_nmapExecutionId', JSON.stringify(val))
  }
  const syncNmapExecuting = (val) => {
    setNmapExecuting(val)
    localStorage.setItem('jmeter_ai_nmapExecuting', JSON.stringify(val))
  }
  const [nmapTarget, setNmapTarget] = useState(savedState.nmapTarget || '')
  const [nmapImportVisible, setNmapImportVisible] = useState(false)
  const [nmapImportContent, setNmapImportContent] = useState('')
  const [nmapSelectedKeys, setNmapSelectedKeys] = useState([])
  const [batchExecuting, setBatchExecuting] = useState(false)
  const [batchStatus, setBatchStatus] = useState(null)
  const [batchId, setBatchId] = useState(null)
  const [nmapImportSelectedKeys, setNmapImportSelectedKeys] = useState([])
  const [nmapImportDialogVisible, setNmapImportDialogVisible] = useState(false)
  const [nmapDeleting, setNmapDeleting] = useState(null)
  const [nmapReportMode, setNmapReportMode] = useState('standard')
  const [nmapReportPromptId, setNmapReportPromptId] = useState(null)
  const [categoryMap, setCategoryMap] = useState({})

  // mount恢复：从后端查询最新状态
  useEffect(() => {
    // 生成恢复：有 gen_script_id 就去查脚本是否已生成
    const genId = localStorage.getItem('jmeter_ai_gen_script_id')
    if (genId) {
      setGenerating(true)
      setGenStage('thinking')
      scriptApi.get(genId).then(r => {
        if (r.success) {
          setGeneratedScript(r)
          setGenStage('done')
          setGenerating(false)
          localStorage.setItem('jmeter_ai_last_generated_id', genId)
          localStorage.removeItem('jmeter_ai_generating')
          sessionStorage.removeItem('jmeter_ai_generating')
        }
      }).catch(() => {
        setGenerating(false)
        setGenStage('idle')
      }).finally(() => {
        localStorage.removeItem('jmeter_ai_gen_script_id')
      })
    } else {
      // 已完成的生成，用scriptId去查
      const sid = localStorage.getItem('jmeter_ai_last_generated_id')
      if (sid) scriptApi.get(sid).then(r => { if (r.success) { setGeneratedScript(r); localStorage.removeItem('jmeter_ai_generating') } }).catch(() => { localStorage.removeItem('jmeter_ai_last_generated_id') })
    }
    // 执行中恢复
    const tid = localStorage.getItem('jmeter_ai_last_execution_id')
    if (tid) executeApi.status(tid).then(r => {
      if (r.success) { setExecuting(true); setCurrentTest({ test_id: tid }); setTestStatus({ status: r.data?.status||'unknown', test_id: tid }) }
    }).catch(() => { localStorage.removeItem('jmeter_ai_last_execution_id') })
  }, [])

  const [nmapApiReports, setNmapApiReports] = useState([])

  const fetchNmapApiReports = async () => {
    try {
      const res = await nmapApi.reportList({ type: 'nmap_api', page_size: 10 })
      if (res.success) setNmapApiReports(res.reports || [])
    } catch {}
  }

  const handleNmapApiGenerate = async () => {
    if (!nmapApiTarget.trim()) {
      message.warning(t('testlab.pleaseEnterTargetUrl'))
      return
    }
    setNmapApiGenerating(true)
    setNmapApiGenerated(null)
    try {
      const res = await nmapApi.generateApiTest({
        target: nmapApiTarget,
        requirement: nmapApiRequirement,
        ...(nmapApiUseBuiltinPrompt && nmapApiPromptId ? { prompt_template_id: nmapApiPromptId } : {})
      })
      if (res.success) {
        setNmapApiGenerated(res.content)
        fetchNmapApiReports()
        message.success(t('testlab.apiTestSuggestionGenerated'))
      } else {
        message.error(res.error || t('testlab.generateFailedShort'))
      }
    } catch (e) {
      message.error(t('testlab.generateFailed', { error: e.message }))
    } finally {
      setNmapApiGenerating(false)
    }
  }

  useEffect(() => { fetchNmapApiReports() }, [])
  const [nmapApiTestName, setNmapApiTestName] = useState('')
  const [nmapApiTarget, setNmapApiTarget] = useState('')
  const [nmapApiRequirement, setNmapApiRequirement] = useState('')
  const [nmapApiGenerating, setNmapApiGenerating] = useState(false)
  const [nmapApiGenerated, setNmapApiGenerated] = useState(null)

  const nmapStopPollRef = useRef(null)

  const clearAllState = () => {
    Object.keys(localStorage).filter(k => k.startsWith('jmeter_ai_')).forEach(k => localStorage.removeItem(k))
    setRequirement('')
    setScriptName('')
    setTestName('')
    setGeneratedScript(null)
    setSelectedScript(null)
    setSearchKeyword('')
    setExecuting(false)
    setCurrentTest(null)
    setTestStatus(null)
    setNmapRequirement('')
    setNmapScriptName('')
    setNmapGenerating(false)
    setNmapGenStage('idle')
    setNmapGenerated([])
    setNmapExecuting(false)
    setNmapExecStatus(null)
    setNmapTarget('')
    setNmapImportVisible(false)
    setNmapImportContent('')
    message.success(t('testlab.pageStateCleared'))
  }

  const currentTestRef = useRef(currentTest)
  currentTestRef.current = currentTest

  useEffect(() => {
    // 清理可能残留的生成标记
    try { sessionStorage.removeItem('jmeter_ai_generating') } catch {}
    fetchScripts(searchKeyword)

    socketRef.current = io('/test', { transports: ['polling'] })

    socketRef.current.on('test_status_update', (data) => {
      const testId = currentTestRef.current?.test_id
      if (testId && data.test_id === testId) {
        setTestStatus(data)
        if (data.status === 'completed' || data.status === 'failed' || data.status === 'stopped' || data.status === 'stalled') {
          setExecuting(false)
          if (data.status === 'completed') {
            message.success(t('testlab.testExecutionCompleted'))
          } else if (data.status === 'stalled') {
            message.warning(t('testlab.testExecution') + t('testlab.statusStalled') + '：' + (data.message || ''))
          } else {
            message.error(t('testlab.testExecution') + (data.status === 'stopped' ? t('testlab.stopped') : t('testlab.failed')) + '：' + data.message)
          }
        }
      }
    })

// 恢复页面后检查是否有正在执行的测试
    const testId = currentTest?.test_id || testStatus?.test_id
    if (testId && executing) {
      executeApi.status(testId).then(res => {
        if (res.success && res.data) {
          setTestStatus(res.data)
          if (res.data.status === 'running' || res.data.status === 'pending' || res.data.status === 'validating') {
            setExecuting(true)
          } else if (res.data.status === 'completed' || res.data.status === 'failed' || res.data.status === 'stopped' || res.data.status === 'stalled') {
            setExecuting(false)
          }
        }
      }).catch(() => {
        setExecuting(false)
        setCurrentTest(null)
        setTestStatus(null)
      })
    } else if (executing && !testId) {
      setExecuting(false)
    }

    // 恢复批量执行状态
    if (batchId && batchExecuting) {
      const pollBatch = () => {
        executeApi.batchResult(batchId).then(r => {
          if (r.success) {
            setBatchStatus(r)
            if (r.status === 'running') {
              setTimeout(pollBatch, 3000)
            } else {
              setBatchExecuting(false)
              setBatchId(null)
            }
          } else {
            setBatchExecuting(false)
            setBatchId(null)
          }
        }).catch(() => {
          setBatchExecuting(false)
          setBatchId(null)
        })
      }
      pollBatch()
    } else {
      console.log('[Restore] no test to resume:', !!currentTest, executing)
    }

    // 恢复 nmap 扫描状态：先停旧链再开新链，避免多个轮询同时跑
    if (nmapStopPollRef.current) {
      nmapStopPollRef.current()
      nmapStopPollRef.current = null
    }
    if (nmapExecuting && nmapExecIdRef.current) {
      nmapApi.result(nmapExecIdRef.current).then(res => {
        if (res.success && res.status === 'running') {
          nmapStopPollRef.current = pollNmapResult(nmapExecIdRef.current)
        } else if (res.success) {
          setNmapExecStatus({
            status: res.status,
            message: res.status === 'completed' ? t('testlab.scanCompletedMsg') : res.status === 'failed' ? t('testlab.scanFailedMsg') : t('testlab.scanStoppedMsg'),
            result: res,
            progress: res.status === 'completed' ? 100 : 100
          })
          syncNmapExecuting(false)
          nmapExecIdRef.current = null
          localStorage.setItem('jmeter_ai_nmapExecutionId', JSON.stringify(null))
        } else {
          syncNmapExecuting(false)
          nmapExecIdRef.current = null
          localStorage.setItem('jmeter_ai_nmapExecutionId', JSON.stringify(null))
        }
      }).catch(() => {
        syncNmapExecuting(false)
        nmapExecIdRef.current = null
        localStorage.setItem('jmeter_ai_nmapExecutionId', JSON.stringify(null))
      })
    } else if (!nmapExecIdRef.current && nmapExecStatus) {
      // 没有 executionId 却有残留状态（例如 API 未返回前刷新页面），清除脏状态
      syncNmapExecuting(false)
      setNmapExecStatus(null)
      localStorage.setItem('jmeter_ai_nmapExecStatus', JSON.stringify(null))
    }

    // 自动刷新脚本列表（每30秒）
    const refreshInterval = setInterval(() => {
      fetchScripts(searchKeywordRef.current)
    }, 30000)

    return () => {
      clearInterval(refreshInterval)
      if (nmapStopPollRef.current) {
        nmapStopPollRef.current()
        nmapStopPollRef.current = null
      }
      if (socketRef.current) {
        socketRef.current.disconnect()
        socketRef.current = null
      }
    }
  }, [])

  const fetchScripts = async (keyword = '') => {
    try {
      const res = await scriptApi.list(keyword)
      if (res.success) {
        setScripts(res.scripts || [])
      }
    } catch (error) {
      console.error('获取脚本列表失败:', error)
    }
  }

  const searchTimerRef = useRef(null)
  const handleSearch = (value) => {
    setSearchKeyword(value)
    if (searchTimerRef.current) clearTimeout(searchTimerRef.current)
    searchTimerRef.current = setTimeout(() => {
      fetchScripts(value)
    }, 300)
  }

  const handleImportFile = async (file) => {
    const formData = new FormData()
    formData.append('file', file)
    setImporting(true)
    try {
      const res = await scriptApi.import(formData)
      if (res.success) {
        message.success(t('testlab.scriptImportSuccess', { name: res.name }))
        setImportModalVisible(false)
        setImportContent('')
        fetchScripts(searchKeyword)
      } else {
        message.error(t('testlab.importFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('testlab.importFailed', { error: error.message }))
    } finally {
      setImporting(false)
    }
    return false
  }

  const handleImportContent = async () => {
    if (!importContent.trim()) {
      message.warning(t('testlab.pleasePasteJmxContent'))
      return
    }
    setImporting(true)
    try {
      const res = await scriptApi.import({ content: importContent })
      if (res.success) {
        message.success(t('testlab.scriptImportSuccess', { name: res.name }))
        setImportModalVisible(false)
        setImportContent('')
        fetchScripts(searchKeyword)
      } else {
        message.error(t('testlab.importFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('testlab.importFailed', { error: error.message }))
    } finally {
      setImporting(false)
    }
  }

  const handleDeleteScript = async (scriptId, name) => {
    setDeletingId(scriptId)
    try {
      const res = await scriptApi.delete(scriptId)
      if (res.success) {
        message.success(t('testlab.scriptDeleted', { name }))
        if (selectedScript && selectedScript.name === name) {
          setSelectedScript(null)
        }
        fetchScripts(searchKeyword)
      } else {
        message.error(t('testlab.deleteFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('testlab.deleteFailed', { error: error.message }))
    } finally {
      setDeletingId(null)
    }
  }

  const handleDeleteSelected = async () => {
    const ids = selectedRowKeys
    if (ids.length === 0) {
      message.warning(t('testlab.pleaseSelectScriptsToDelete'))
      return
    }
    let successCount = 0
    let failCount = 0
    for (const id of ids) {
      try {
        const res = await scriptApi.delete(id)
        if (res.success) {
          successCount++
        } else {
          failCount++
        }
      } catch {
        failCount++
      }
    }
    if (successCount > 0) {
      message.success(t('testlab.deleteSuccess', { successCount, failCount }))
      setSelectedRowKeys([])
      fetchScripts(searchKeyword)
    } else {
      message.error(t('testlab.deleteFailedShort'))
    }
  }

  const handleExportScript = (scriptId) => {
    const a = document.createElement('a')
    a.href = scriptApi.export(scriptId)
    a.style.display = 'none'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
  }

  const handleExportSelected = async () => {
    const ids = selectedRowKeys.length > 0 ? selectedRowKeys : scripts.map(s => s.script_id || s.name)
    try {
      const response = await fetch('/api/script/export/batch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ script_ids: ids })
      })
      if (!response.ok) {
        const err = await response.json().catch(() => ({}))
        throw new Error(err.error || t('testlab.exportFailed'))
      }
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `scripts_${dayjs().format('YYYYMMDD_HHmmss')}.zip`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
      message.success(t('testlab.exportSuccess', { count: ids.length }))
    } catch (error) {
      message.error(t('testlab.exportFailed', { error: error.message }))
    }
  }

  const handleImportSelectedToExec = () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('testlab.pleaseSelectScriptsFirst'))
      return
    }
    const firstSelected = scripts.find(s => (s.script_id || s.name) === selectedRowKeys[0])
    if (firstSelected) {
      setSelectedScript(firstSelected)
      setGeneratedScript(null)
      const cleanName = firstSelected.name.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx').replace('.jmx', '')
      setTestName(cleanName)
      message.success(t('testlab.scriptImportedToExec', { name: cleanName }))
    }
  }

  const handlePickTestNameFromLibrary = (scriptId) => {
    if (!scriptId) {
      setTestNameImportVisible(false)
      setTestNameSelectedKeys([])
      return
    }
    const picked = scripts.find(s => (s.script_id || s.name) === scriptId)
    if (picked) {
      setSelectedScript(picked)
      setGeneratedScript(null)
      const cleanName = picked.name.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx').replace('.jmx', '')
      setTestName(cleanName)
      message.success(t('testlab.scriptImportedToExec', { name: cleanName }))
    }
    setTestNameImportVisible(false)
    setTestNameSelectedKeys([])
  }

  const handleParseFile = async (file) => {
    const MAX_SIZE = 3 * 1024 * 1024 // 3MB
    if (file.size > MAX_SIZE) {
      message.error(t('testlab.fileSizeExceeded'))
      return false
    }
    if (requirement.trim()) {
      return new Promise((resolve) => {
        Modal.confirm({
          title: t('testlab.requirementBoxHasContent'),
          content: t('testlab.importReplaceContent'),
          okText: t('testlab.replace'),
          cancelText: t('testlab.mergeAppend'),
          onOk: async () => {
            resolve(await doParseFile(file, false))
          },
          onCancel: async () => {
            resolve(await doParseFile(file, true))
          }
        })
      })
    }
    return await doParseFile(file, false)
  }

  const doParseFile = async (file, mergeMode) => {
    flushSync(() => { setGenerating(true) })
          sessionStorage.setItem('jmeter_ai_generating', 'true')
    saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating: true, genStage, nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting, nmapExecStatus })
    try {
      const res = await scriptApi.parseFile(file)
      if (res.success) {
        setRequirement(prev => mergeMode ? (prev + '\n' + res.content) : res.content)
        message.success(t('testlab.parseSuccess', { name: file.name, mode: mergeMode ? t('testlab.mergeAppendShort') : t('testlab.replace') }), 4)
      } else {
        message.error(t('testlab.parseFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('testlab.parseFailed', { error: error.message }))
    } finally {
      setGenerating(false)
      try { sessionStorage.removeItem('jmeter_ai_generating') } catch {}
    }
    return false
  }

  const handleGenerateScript = async () => {
    let finalRequirement = requirement
    if (reqTableData.length > 0) {
      const tableText = reqTableData.filter(r => r.url).map(r => {
        let row = `| ${r.url} | ${r.method || 'GET'} | ${r.params || ''} |`
        return row
      }).join('\n')
      if (tableText) {
        const header = t('testlab.requestTableHeader')
        const separator = '|-----|---------|---------|'
        finalRequirement = finalRequirement + '\n\n' + header + '\n' + separator + '\n' + tableText
      }
    }
    if (!scriptName.trim()) {
      message.warning(t('testlab.pleaseEnterScriptName'))
      return
    }
    if (!finalRequirement.trim()) {
      message.warning(t('testlab.pleaseEnterTestRequirement'))
      return
    }

    setGenerating(true)
    setGenStage('thinking')
    setStreamContent('')
    setGeneratedScript(null)
    const scriptId = crypto.randomUUID()
    localStorage.setItem('jmeter_ai_gen_script_id', scriptId)
    sessionStorage.setItem('jmeter_ai_generating', 'true')
    localStorage.setItem('jmeter_ai_generating', 'true')
    sessionStorage.setItem('jmeter_ai_gen_name', scriptName || '')

    abortControllerRef.current = new AbortController()
    let _success = false
    try {
      setGenStage('parsing')
      const res = await scriptApi.generate({
        script_id: scriptId,
        requirement: finalRequirement,
        name: scriptName || undefined,
        description: scriptDescription || undefined,
        ...(useBuiltinPrompt && jmeterPromptId ? { prompt_template_id: jmeterPromptId } : {})
      }, { signal: abortControllerRef.current.signal })

      if (res.success) {
        _success = true
        setGenStage('saving')
        setGeneratedScript(res)
        localStorage.setItem('jmeter_ai_last_generated_id', res.script_id)
        localStorage.removeItem('jmeter_ai_generating')
        sessionStorage.removeItem('jmeter_ai_generating')
        fetchScripts(searchKeyword)
        setGenStage('done')
        message.success(t('testlab.scriptGenerated'))
      } else {
        setGenStage('idle')
        message.error(t('testlab.generateFailed', { error: res.error }))
      }
    } catch (error) {
      if (error.name === 'CanceledError' || error.name === 'AbortError') {
        setGenStage('idle')
        message.info(t('testlab.generationStopped'))
      } else {
        setGenStage('idle')
        message.error(t('testlab.generateFailed', { error: error.message }))
      }
    } finally {
      setGenerating(false)
      abortControllerRef.current = null
      try { sessionStorage.removeItem('jmeter_ai_generating'); localStorage.removeItem('jmeter_ai_generating') } catch {}
      if (!_success) { setGenStage('idle') }
    }
  }

  const handleStopGenerate = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
    }
    setGenerating(false)
    setGenStage('idle')
    try { localStorage.removeItem('jmeter_ai_gen_script_id'); sessionStorage.removeItem('jmeter_ai_generating') } catch {}
    abortControllerRef.current = null
    message.info(t('testlab.generationStopped'))
  }

  const handleExecuteTest = async () => {
    if (!generatedScript && !selectedScript) {
      message.warning(t('testlab.pleaseGenerateOrSelectScript'))
      return
    }

    const scriptId = generatedScript?.script_id || selectedScript?.script_id
    if (!scriptId) {
      message.warning(t('testlab.invalidScriptId'))
      return
    }

    flushSync(() => { setExecuting(true) })
    setTestStatus(null)
    try {
      const res = await executeApi.start({
        script_id: scriptId,
        test_name: testName || `${t('testlab.testPrefix')}_${dayjs().format('MMDD_HHmmss')}`
      })

      if (res.success) {
        message.success(t('testlab.testStarted'))
        setCurrentTest(res)
        localStorage.setItem('jmeter_ai_last_execution_id', res.test_id)
        setTestStatus({
          test_id: res.test_id,
          status: 'pending',
          progress: 0,
          message: t('testlab.preparingToExecute')
        })
        saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest: res, testStatus: { test_id: res.test_id, status: 'pending', progress: 0, message: t('testlab.preparingToExecute') }, executing: true, generating, genStage, nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting, nmapExecStatus })
      } else {
        message.error(t('testlab.startFailed', { error: res.error }))
        setExecuting(false)
        saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest: null, testStatus: null, executing: false, generating, genStage, nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting, nmapExecStatus })
      }
    } catch (error) {
      message.error(t('testlab.startFailed', { error: error.message }))
      setExecuting(false)
      saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest: null, testStatus: null, executing: false, generating, genStage, nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting, nmapExecStatus })
    }
  }

  const handleStopTest = async () => {
    if (!currentTest) return
    try {
      await executeApi.stop(currentTest.test_id)
      message.info(t('testlab.stopCommandSent'))
    } catch (error) {
      message.error(t('testlab.stopFailed', { error: error.message }))
    }
  }

  const handleJmeterBatchExecute = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('testlab.pleaseSelectScriptsToExec'))
      return
    }
    setBatchExecuting(true)
    setBatchId(null)
    setTestStatus(null)
    const keys = [...selectedRowKeys]
    setSelectedRowKeys([])
    try {
      const res = await executeApi.batchExecute({ script_ids: keys })
      if (res.success && res.batch_id) {
        setBatchId(res.batch_id)
        message.success(t('testlab.batchExecStarted', { total: res.total }))
      } else if (res.success && !res.batch_id) {
        // batch_id 缺失，查 batch-list 兜底
        const listRes = await executeApi.batchList()
        const running = listRes.batches?.find(b => b.status === 'running')
        if (running) {
          setBatchId(running.batch_id)
          message.success(t('testlab.batchExecStarted', { total: running.total }))
        } else {
          message.error(t('testlab.batchExecutionNoId'))
          setBatchExecuting(false)
          setBatchId(null)
        }
      } else {
        message.error(t('testlab.startFailed', { error: res.error || t('testlab.unknownError') }))
        setBatchExecuting(false)
        setBatchId(null)
      }
    } catch (error) {
      message.error(t('testlab.startFailed', { error: error.message }))
      setBatchExecuting(false)
      setBatchId(null)
    }
  }

  const handleBatchStop = () => {
    setBatchId(null)
    setBatchExecuting(false)
  }

  const handleViewScript = (script) => {
    setSelectedScript(script)
    setScriptModalVisible(true)
  }

  const handleViewReport = async (testId) => {
    try {
      const res = await reportApi.view(testId)
      if (res.success) {
        setReportContent(res.content)
        setReportModalVisible(true)
      }
    } catch (error) {
      message.error(t('testlab.loadReportFailed'))
    }
  }

  const getCurrentStep = () => {
    if (!testStatus) return -1
    const statusMap = {
      pending: 0,
      validating: 0,
      running: 1,
      analyzing: 2,
      reporting: 3,
      completed: 4,
      failed: 4,
      stopped: 4,
      stalled: 4
    }
    return statusMap[testStatus.status] || 0
  }

  const scriptColumns = [
    {
      title: t('testlab.scriptName'),
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
      render: (text) => (
        <Tooltip title={text}>
          <span style={{ cursor: 'pointer' }}>{text?.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx') || text || '-'}</span>
        </Tooltip>
      )
    },
    {
      title: 'ID',
      dataIndex: 'script_id',
      key: 'script_id',
      width: 140,
      ellipsis: true,
      render: (v) => <span style={{ fontSize: 11, color: '#999' }}>{v || '-'}</span>
    },
    {
      title: t('testlab.modifyTime'),
      dataIndex: 'modified',
      key: 'modified',
      width: 140,
      render: (time) => dayjs(time).format('MM-DD HH:mm')
    },
    {
      title: t('testlab.userName'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 100,
      align: 'center',
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    }
  ]

  useEffect(() => {
    fetchNmapScripts()
    // 加载分类映射（用于显示名）
    promptApi.listCategories().then(r => {
      if (r.success) {
        const map = {}
        ;(r.categories || []).forEach(c => { map[c.code] = c })
        setCategoryMap(map)
      }
    }).catch(() => {})
    // 加载全部 prompt（分类由前端筛选）
    promptApi.list().then(r => { if (r.success) { const t = r.templates || []; setJmeterPrompts(t); setNmapPrompts(t); setNmapApiPrompts(t) } }).catch(() => {})
  }, [])

  const handleJmeterCategoryChange = (category) => {
    setJmeterPromptCategory(category)
    setJmeterPromptId(null)
    promptApi.list(category || '').then(r => { if (r.success) setJmeterPrompts(r.templates || []) }).catch(() => {})
  }

  const handleNmapCategoryChange = (category) => {
    setNmapPromptCategory(category)
    setNmapPromptId(null)
    promptApi.list(category || '').then(r => { if (r.success) setNmapPrompts(r.templates || []) }).catch(() => {})
  }

  const handleNmapApiCategoryChange = (category) => {
    setNmapApiPromptCategory(category)
    setNmapApiPromptId(null)
    promptApi.list(category || '').then(r => { if (r.success) setNmapApiPrompts(r.templates || []) }).catch(() => {})
  }

  const fetchNmapScripts = async (keyword = '') => {
    try {
      const res = await nmapApi.list(keyword)
      if (res.success) {
        setNmapScripts(res.scripts || [])
      }
    } catch (error) {
      console.error('获取 Nmap 脚本列表失败:', error)
    }
  }

  const handleNmapGenerate = async () => {
    if (!nmapScriptName.trim()) {
      message.warning(t('testlab.pleaseEnterScriptName'))
      return
    }
    if (!nmapRequirement.trim()) {
      message.warning(t('testlab.pleaseEnterScanRequirement'))
      return
    }

    setNmapGenerating(true)
    setNmapGenStage('thinking')
    setNmapGenerated([])
    sessionStorage.setItem('jmeter_ai_generating', 'true')

    try {
      setNmapGenStage('thinking')
      const res = await nmapApi.generate({
        requirement: nmapRequirement,
        name: nmapScriptName,
        description: nmapScriptDescription || undefined,
        ...(nmapUseBuiltinPrompt && nmapPromptId ? { prompt_template_id: nmapPromptId } : {})
      })

      setNmapGenStage('parsing')
      setNmapGenStage('saving')
      if (res.success) {
        setNmapGenerated([res])
        setNmapGenStage('done')
        message.success(t('testlab.scriptGeneratedName', { name: res.name }))
        fetchNmapScripts()
      } else {
        setNmapGenStage('idle')
        message.error(res.error || t('testlab.generateFailedShort'))
      }
    } catch (error) {
      setNmapGenStage('idle')
      message.error(t('testlab.generateFailed', { error: error.message }))
    } finally {
      setNmapGenerating(false)
      try { sessionStorage.removeItem('jmeter_ai_generating') } catch {}
    }
  }

  const handleNmapExecute = async () => {
    const firstScript = nmapGenerated?.[0]
    if (!firstScript?.scan_id) {
      message.warning(t('testlab.pleaseImportScriptFirst'))
      return
    }
    if (!nmapTarget.trim()) {
      message.warning(t('testlab.pleaseEnterScanTarget'))
      return
    }

    flushSync(() => { setNmapExecuting(true); setNmapExecStatus({ status: 'running', message: t('testlab.scanStarting'), progress: 0 }) })
    saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating: false, genStage: 'idle', nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting: true })

    try {
      const res = await nmapApi.execute({
        scan_id: firstScript.scan_id,
        target: nmapTarget,
        name: nmapScriptName || `scan_${Date.now()}`,
        ...(nmapReportMode === 'prompt' && nmapReportPromptId ? { prompt_template_id: nmapReportPromptId } : {})
      })

      if (res.success) {
        syncNmapExecId(res.execution_id)
        saveForm({ nmapExecStatus: { status: 'running', message: t('testlab.scanStarting'), progress: 0 } })
        nmapStopPollRef.current = pollNmapResult(res.execution_id)
      } else {
        setNmapExecStatus({ status: 'failed', message: res.error })
        syncNmapExecuting(false)
      }
    } catch (error) {
      setNmapExecStatus({ status: 'failed', message: error.message })
      syncNmapExecuting(false)
    }
  }

  const pollNmapProgress = useRef(0)

  const pollNmapResult = (executionId) => {
    pollNmapProgress.current = 0
    let stopped = false
    const poll = async () => {
      if (stopped) return
      try {
        pollNmapProgress.current = Math.min(pollNmapProgress.current + 12, 92)
        const res = await nmapApi.result(executionId)
        if (stopped) return
        if (res.success) {
          setNmapExecStatus(prev => ({
            status: res.status,
            message: res.ai_status === 'analyzing' ? t('testlab.generatingAiAnalysis') :
                     res.status === 'completed' ? t('testlab.scanCompletedMsg') : 
                     res.status === 'stopped' ? t('testlab.scanStoppedMsg') : 
                     res.status === 'failed' ? t('testlab.scanFailedMsg') :
                     res.status === 'timeout' ? (res.error || t('testlab.scanTimeoutMsg')) :
                     res.status === 'error' ? (res.error || t('testlab.scanErrorMsg')) : t('testlab.scanning'),
            result: res,
            progress: res.status === 'failed' || res.status === 'timeout' || res.status === 'error' ? 100 :
                      res.ai_status === 'analyzing' || (res.status === 'completed' && !res.ai_analysis) ? pollNmapProgress.current :
                      res.status === 'completed' ? 100 : pollNmapProgress.current
          }))

          if (res.status === 'running' || (res.status === 'completed' && res.ai_status === 'analyzing')) {
            if (!stopped) setTimeout(poll, 2000)
          } else {
            syncNmapExecuting(false)
            nmapExecIdRef.current = null
            localStorage.setItem('jmeter_ai_nmapExecutionId', JSON.stringify(null))
            pollNmapProgress.current = 0
            saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating: false, genStage: 'idle', nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting: false, nmapExecStatus: { status: res.status, message: res.status === 'completed' ? t('testlab.scanCompletedMsg') : res.status === 'failed' ? t('testlab.scanFailedMsg') : res.status === 'stopped' ? t('testlab.scanStoppedMsg') : t('testlab.scanEnded'), result: res, progress: res.ai_status === 'analyzing' || (res.status === 'completed' && !res.ai_analysis) ? pollNmapProgress.current : res.status === 'completed' ? 100 : res.status === 'failed' ? 100 : pollNmapProgress.current } })
          }
        } else {
          syncNmapExecuting(false)
          nmapExecIdRef.current = null
          localStorage.setItem('jmeter_ai_nmapExecutionId', JSON.stringify(null))
          pollNmapProgress.current = 0
          saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating: false, genStage: 'idle', nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting: false, nmapExecStatus: { status: 'failed', message: res.error || t('testlab.scanFailedMsg'), progress: 100 } })
        }
      } catch (error) {
        if (stopped) return
        setNmapExecStatus({ status: 'failed', message: error.message, progress: 100 })
        setNmapExecuting(false)
        nmapExecIdRef.current = null
        pollNmapProgress.current = 0
        saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating: false, genStage: 'idle', nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting: false, nmapExecStatus: { status: 'failed', message: error.message, progress: 100 } })
      }
    }
    poll()
    return () => { stopped = true }
  }

  const handleNmapBatchExecute = async () => {
    if (nmapSelectedKeys.length === 0) {
      message.warning(t('testlab.pleaseSelectScriptsToExec'))
      return
    }
    setBatchExecuting(true)
    setBatchStatus({ total: nmapSelectedKeys.length, current: 0, status: 'running', results: [] })
    setNmapExecStatus(null)
    try {
      const res = await nmapApi.batchExecute({ script_ids: nmapSelectedKeys })
      if (res.success) {
        message.success(t('testlab.nmapBatchExecStarted', { total: res.total }))
        const poll = async () => {
          try {
            const r = await nmapApi.batchResult(res.batch_id)
            if (r.success) {
              setBatchStatus(r)
              if (r.status === 'running') setTimeout(poll, 3000)
              else { setBatchExecuting(false); message.success(t('testlab.nmapComplete', { completed: r.results.filter(x => x.status === 'completed').length, total: r.total })) }
            }
          } catch { setBatchExecuting(false) }
        }
        setTimeout(poll, 3000)
      } else { message.error(t('testlab.startFailedShort')); setBatchExecuting(false) }
    } catch (error) { message.error(error.message); setBatchExecuting(false) }
  }

  const handleNmapStop = async () => {
    const execId = nmapExecIdRef.current
    if (execId) {
      try {
        await nmapApi.stop(execId)
      } catch (e) {
        console.error('Nmap stop API error:', e)
      }
    }
    // 停掉轮询
    if (nmapStopPollRef.current) {
      nmapStopPollRef.current()
      nmapStopPollRef.current = null
    }
    // 强制写回 localStorage，stop 按钮必须真正生效
    syncNmapExecuting(false)
    nmapExecIdRef.current = null
    localStorage.setItem('jmeter_ai_nmapExecutionId', JSON.stringify(null))
    setNmapExecStatus({ status: 'stopped', message: t('testlab.scanStoppedMsg'), progress: 100 })
    saveForm({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating: false, genStage: 'idle', nmapRequirement, nmapScriptName, nmapGenerated, nmapTarget, nmapExecuting: false, nmapExecStatus: { status: 'stopped', message: t('testlab.scanStoppedMsg'), progress: 100 } })
    message.info(t('testlab.scanStoppedMsg'))
  }

  const handleNmapDelete = async (scanId) => {
    setNmapDeleting(scanId)
    try {
      await nmapApi.delete(scanId)
      message.success(t('testlab.nmapScriptDeleted'))
      fetchNmapScripts()
      setNmapGenerated(prev => prev.filter(s => s.scan_id !== scanId))
    } catch (error) {
      message.error(t('testlab.deleteFailed', { error: error.message }))
    } finally {
      setNmapDeleting(null)
    }
  }

  const handleNmapImport = () => {
    setNmapImportVisible(true)
  }

  const handleOpenNmapImportDialog = () => {
    setNmapImportDialogVisible(true)
    setNmapImportSelectedKeys([])
  }

  const handleConfirmNmapImport = () => {
    if (nmapImportSelectedKeys.length === 0) {
      message.warning(t('testlab.pleaseSelectAtLeastOne'))
      return
    }
    const selected = nmapScripts.filter(s => nmapImportSelectedKeys.includes(s.scan_id))
    setNmapGenerated(prev => {
      const existingIds = new Set(prev.map(s => s.scan_id))
      const newScripts = selected.filter(s => !existingIds.has(s.scan_id))
      return [...prev, ...newScripts]
    })
    setNmapImportDialogVisible(false)
    setNmapImportSelectedKeys([])
    message.success(t('testlab.nmapScriptsImported', { count: selected.length }))
  }

  const handleNmapImportSelectAll = () => {
    if (nmapImportSelectedKeys.length === nmapScripts.length) {
      setNmapImportSelectedKeys([])
    } else {
      setNmapImportSelectedKeys(nmapScripts.map(s => s.scan_id))
    }
  }

  const handleRemoveNmapScript = (scanId) => {
    setNmapGenerated(prev => prev.filter(s => s.scan_id !== scanId))
  }

  const handleNmapImportOk = async () => {
    if (!nmapImportContent.trim()) {
      message.warning(t('testlab.pleaseEnterScriptContent'))
      return
    }
    try {
      const res = await nmapApi.import({ content: nmapImportContent })
      if (res.success) {
        setNmapGenerated([{ content: res.content, name: res.name, scan_id: res.scan_id }])
        setNmapImportVisible(false)
        setNmapImportContent('')
        message.success(t('testlab.nmapScriptImportSuccess'))
      }
    } catch (error) {
      message.error(t('testlab.importFailed', { error: error.message }))
    }
  }

  return (
    <div className="fade-in">
      <Tabs defaultActiveKey="generate" size="large">
        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <RobotOutlined style={{ color: '#1890ff', marginRight: 6 }} />
              {t('testlab.tabGenerate')}
            </span>
          }
          key="generate"
        >
          <Row gutter={[16, 16]} align="stretch">
            <Col xs={24} lg={12} style={{ display: 'flex' }}>
              <Card
                title={
                  <Space>
                    <RobotOutlined style={{ color: '#1890ff', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardSmartScriptGen')}</span>
                  </Space>
                }
                bordered={false}
                style={{ width: '100%', borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
              >
                <Space direction="vertical" style={{ width: '100%' }} size="middle">
                  {/* 脚本名称 */}
                  <div style={{ background: '#f6ffed', padding: '12px 16px', borderRadius: 8, border: '1px solid #b7eb8f' }}>
                    <Space size={4} style={{ marginBottom: 8 }}>
                      <Tag color="green" size="small">{t('testlab.step1')}</Tag>
                      <Text strong style={{ fontSize: 14 }}>{t('testlab.scriptName')} <span style={{ color: '#ff4d4f' }}>*</span></Text>
                    </Space>
                    <Input
                      placeholder={t('testlab.scriptNamePlaceholder')}
                      value={scriptName}
                      onChange={(e) => setScriptName(e.target.value)}
                      prefix={<FileTextOutlined style={{ color: '#52c41a' }} />}
                      style={{ borderRadius: 6 }}
                    />
                  </div>

                  {/* 脚本描述 */}
                  <div style={{ background: '#fff7e6', padding: '12px 16px', borderRadius: 8, border: '1px solid #ffd591' }}>
                    <Space size={4} style={{ marginBottom: 8 }}>
                      <Tag color="orange" size="small">{t('testlab.description')}</Tag>
                      <Text strong style={{ fontSize: 14 }}>{t('testlab.scriptDescriptionOptional')}</Text>
                    </Space>
                    <Input
                      placeholder={t('testlab.scriptDescPlaceholder')}
                      value={scriptDescription}
                      onChange={e => setScriptDescription(e.target.value)}
                      prefix={<FileTextOutlined style={{ color: '#fa8c16' }} />}
                      style={{ borderRadius: 6 }}
                    />
                  </div>

                  {/* 接口表格 */}
                  <div style={{ marginBottom: 8 }}>
                    <Button
                      type="link"
                      size="small"
                      onClick={() => setReqTableVisible(!reqTableVisible)}
                      style={{ padding: 0 }}
                    >
                      {reqTableVisible ? t('testlab.collapseApiTable') : t('testlab.addApiTable')}
                    </Button>
                    {reqTableData.length > 0 && <Tag color="blue" style={{ marginLeft: 8 }}>{t('testlab.apiUnit', { count: reqTableData.filter(r => r.url).length })}</Tag>}
                  </div>
                  {reqTableVisible && (
                    <div style={{ marginBottom: 12, border: '1px solid #d9d9d9', borderRadius: 6, overflow: 'hidden' }}>
                      <Table
                        dataSource={reqTableData}
                        pagination={false}
                        size="small"
                        rowKey={(r, i) => i}
                        style={{ marginBottom: 0 }}
                        columns={[
                          { title: 'URL', dataIndex: 'url', width: '45%', render: (text, record, index) => <Input size="small" placeholder={t('testlab.apiUsersPlaceholder')} value={text} onChange={e => { const d = [...reqTableData]; d[index].url = e.target.value; setReqTableData(d) }} /> },
                          { title: t('testlab.methodCol'), dataIndex: 'method', width: '15%', render: (text, record, index) => <Select size="small" value={text || 'GET'} onChange={v => { const d = [...reqTableData]; d[index].method = v; setReqTableData(d) }} style={{ width: '100%' }} options={[{ value: 'GET', label: 'GET' }, { value: 'POST', label: 'POST' }, { value: 'PUT', label: 'PUT' }, { value: 'DELETE', label: 'DELETE' }, { value: 'PATCH', label: 'PATCH' }]} /> },
                          { title: t('testlab.paramsCol'), dataIndex: 'params', width: '30%', render: (text, record, index) => <Input size="small" placeholder={t('testlab.jsonPlaceholder')} value={text} onChange={e => { const d = [...reqTableData]; d[index].params = e.target.value; setReqTableData(d) }} /> },
                          { title: '', width: 40, render: (_, record, index) => <Button size="small" type="text" danger icon={<DeleteOutlined />} onClick={() => { const d = [...reqTableData]; d.splice(index, 1); setReqTableData(d) }} /> }
                        ]}
                        footer={() => <Button type="dashed" size="small" block icon={<PlusOutlined />} onClick={() => setReqTableData([...reqTableData, { url: '', method: 'GET', params: '' }])}>{t('testlab.addApi')}</Button>}
                      />
                    </div>
                  )}

                  {/* 需求描述 */}
                  <div style={{ background: '#e6f7ff', padding: '12px 16px', borderRadius: 8, border: '1px solid #91d5ff' }}>
                    <Space size={4} style={{ marginBottom: 8 }}>
                      <Tag color="blue" size="small">{t('testlab.step2')}</Tag>
                      <Text strong style={{ fontSize: 14 }}>{t('testlab.testRequirement')}</Text>
                    </Space>
                    <TextArea
                      rows={5}
                      placeholder={t('testlab.requirementPlaceholder')}
                      value={requirement}
                      onChange={(e) => setRequirement(e.target.value)}
                      style={{ borderRadius: 6, resize: 'none' }}
                    />
                    <Text type="secondary" style={{ fontSize: 12, marginTop: 6, display: 'block' }}>
                      {t('testlab.detailTip')}
                    </Text>
                  </div>

                  {/* 生成按钮 */}
                  <Button
                    type="primary"
                    icon={<RobotOutlined />}
                    onClick={handleGenerateScript}
                    loading={generating}
                    disabled={generating}
                    block
                    size="large"
                    style={{
                      borderRadius: 8,
                      height: 48,
                      fontSize: 16,
                      fontWeight: 600,
                      background: generating ? undefined : 'linear-gradient(135deg, #1890ff 0%, #36cfc9 100%)'
                    }}
                  >
                    {generating ? t('testlab.aiGeneratingScript') : t('testlab.generateJmeterScript')}
                  </Button>
                  {generating && (
                    <Button
                      danger
                      icon={<StopOutlined />}
                      onClick={handleStopGenerate}
                      size="middle"
                      block
                      style={{ borderRadius: 8 }}
                    >
                      {t('testlab.stopGenerate')}
                    </Button>
                  )}

                  {/* 导入 + Prompt */}
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                    <Space size={4}>
                      <Switch checked={useBuiltinPrompt} onChange={v => { setUseBuiltinPrompt(v); if (!v) setJmeterPromptId(null) }} size="small" />
                      <Text type="secondary" style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{t('testlab.builtinPrompt')}</Text>
                    </Space>
                    <Upload
                      accept=".xlsx,.xltx,.xltm,.csv,.txt,.md"
                      showUploadList={false}
                      beforeUpload={handleParseFile}
                      style={{ flex: 1 }}
                    >
                      <Button
                        icon={<UploadOutlined />}
                        block
                        disabled={generating}
                        style={{ borderRadius: 6, height: 40, fontSize: 14, color: 'rgba(0,0,0,0.85)' }}
                      >
                        {t('testlab.importRequirementFile')}
                      </Button>
                    </Upload>
                    {useBuiltinPrompt && (
                      <Space direction="vertical" size={4} style={{ width: '100%' }}>
                        <Select
                          allowClear
                          placeholder={t('testlab.selectCategoryPlaceholder')}
                          style={{ width: '100%', height: 36 }}
                          value={jmeterPromptCategory}
                          onChange={handleJmeterCategoryChange}
                          options={Object.entries(categoryMap).map(([k, v]) => ({ value: k, label: v.label || k }))}
                        />
                        <Select
                          allowClear
                          showSearch
                          placeholder={<span style={{ color: 'rgba(0,0,0,0.85)', fontWeight: 600, fontSize: 14 }}>{t('testlab.promptSelect')}</span>}
                          value={jmeterPromptId}
                          onChange={async (id) => {
                            setJmeterPromptId(id)
                            if (id) {
                              try {
                                const res = await promptApi.get(id)
                                if (res.success) {
                                  setPromptContent(res.template?.content || '')
                                  setPromptModalVisible(true)
                                }
                              } catch {}
                            }
                          }}
                          filterOption={(input, option) => (option?.label || '').toLowerCase().includes(input.toLowerCase())}
                          options={jmeterPrompts.map(p => ({ value: p.id, label: p.name }))}
                          style={{ flex: 1, height: 40 }}
                        />
                      </Space>
                    )}
                  </div>
                </Space>
              </Card>
            </Col>

            <Col xs={24} lg={12} style={{ display: 'flex' }}>
              <Card
                title={
                  <Space>
                    <FileTextOutlined style={{ color: '#52c41a', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardGenResult')}</span>
                  </Space>
                }
                bordered={false}
                style={{ width: '100%', borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
              >
                {generating ? (
                  <div style={{ padding: '24px 0' }}>
                    <Steps current={['thinking','parsing','saving'].indexOf(genStage)} size="small">
                      <Step title={t('testlab.stepAiAnalysis')} description={t('testlab.stepAnalyzingDesc')} />
                      <Step title={t('testlab.stepParseResponse')} description={t('testlab.stepParsingDesc')} />
                      <Step title={t('testlab.stepSaveScript')} description={t('testlab.stepSavingDesc')} />
                    </Steps>
                    <Text type="secondary" style={{ display: 'block', textAlign: 'center', marginTop: 12 }}>
                      {genStage === 'thinking' && <Spin size="small" />}
                      {genStage === 'thinking' ? t('testlab.aiAnalyzingProgress') : ''}
                      {genStage === 'parsing' ? t('testlab.parsingAiResponseProgress') : ''}
                      {genStage === 'saving' ? t('testlab.savingScriptProgress') : ''}
                    </Text>
                  </div>
                ) : generatedScript ? (
                  <div>
                    <Alert
                      description={
                        <div>
                          <p style={{fontSize: 13, color: '#52c41a'}}><strong>{t('testlab.scriptNameLabel')}</strong> {generatedScript.name}</p>
                          <p style={{fontSize: 13, color: '#52c41a'}}><strong>{t('testlab.scriptPathLabel')}</strong> {generatedScript.path}</p>
                        </div>
                      }
                      type="success"
                      showIcon
                      style={{ marginBottom: 16 }}
                    />
                    <div style={{ marginTop: 16 }}>
                      <Text strong style={{ fontSize: 14, display: 'block', marginBottom: 8 }}>{t('testlab.recentRecords')}</Text>
                      <Table
                        dataSource={scripts.slice(0, 5)}
                        columns={[
                          {
                            title: t('testlab.fileName'),
                            dataIndex: 'name',
                            key: 'name',
                            ellipsis: true,
                            render: (text) => (
                              <Tooltip title={text}>
                                <span style={{ fontWeight: 500 }}>{text?.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx') || text || '-'}</span>
                              </Tooltip>
                            )
                          },
                          {
                            title: t('testlab.createTime'),
                            dataIndex: 'created_at',
                            key: 'created_at',
                            width: 140,
                            align: 'center',
                            render: (t) => <span style={{ color: '#666' }}>{t ? dayjs(t).format('MM-DD HH:mm') : '-'}</span>
                          },
                          {
                            title: t('testlab.userName'),
                             dataIndex: 'created_by_name',
                            key: 'created_by',
                            width: 90,
                            align: 'center',
                            render: (user) => <span style={{ color: '#666' }}>{user || '-'}</span>
                          }
                        ]}
                        rowKey={(record) => record.script_id || record.name}
                        size="small"
                        pagination={false}
                        bordered
                        locale={{ emptyText: t('testlab.noRecords') }}
                      />
                    </div>
                  </div>
                ) : (
                  <Empty description={t('testlab.noGenResultHint')} />
                )}
              </Card>
            </Col>
          </Row>

          <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
            <Col xs={24} lg={12}>
              <Card title={t('testlab.cardNmapApiExecReport')} bordered={false}>
                <Space direction="vertical" style={{ width: '100%' }} size="large">
                  <div>
                    <Text strong>{t('testlab.nmapApiTestName')}</Text>
                    <Input
                      placeholder={t('testlab.enterTestNameNmap')}
                      value={nmapApiTestName}
                      onChange={e => setNmapApiTestName(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <div>
                    <Text strong>{t('testlab.targetUrlOptional')}</Text>
                    <Input
                      placeholder={t('testlab.apiUrlExample')}
                      value={nmapApiTarget}
                      onChange={e => setNmapApiTarget(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <div>
                    <Text strong>{t('testlab.scanRequirement')}</Text>
                    <TextArea
                      rows={5}
                      placeholder={t('testlab.scanReqPlaceholder2')}
                      value={nmapApiRequirement}
                      onChange={e => setNmapApiRequirement(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <Button
                    type="primary"
                    icon={<ApiOutlined />}
                    onClick={handleNmapApiGenerate}
                    loading={nmapApiGenerating}
                    block
                    size="large"
                  >
                    {nmapApiGenerating ? t('testlab.executing') : t('testlab.generateApiTestSuggestion')}
                  </Button>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                    <Space size={4}>
                      <Switch checked={nmapApiUseBuiltinPrompt} onChange={v => { setNmapApiUseBuiltinPrompt(v); if (!v) setNmapApiPromptId(null) }} size="small" />
                      <Text type="secondary" style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{t('testlab.builtinPrompt')}</Text>
                    </Space>
                    <Upload
                      accept=".nse,.lua,.txt"
                      showUploadList={false}
                      beforeUpload={(file) => {
                        const reader = new FileReader()
                        reader.onload = (e) => {
                          setNmapApiRequirement(e.target.result)
                          message.success(t('testlab.nmapImported', { name: file.name }))
                        }
                        reader.readAsText(file)
                        return false
                      }}
                      style={{ flex: 1 }}
                    >
                      <Button
                        icon={<UploadOutlined />}
                        block
                        style={{ borderRadius: 6, height: 40, fontSize: 14, color: 'rgba(0,0,0,0.85)' }}
                      >
                        {t('testlab.importRequirementFile')}
                      </Button>
                    </Upload>
                    {nmapApiUseBuiltinPrompt && (
                      <Space direction="vertical" size={4} style={{ width: '100%' }}>
                        <Select
                          allowClear
                          placeholder={t('testlab.selectCategoryPlaceholder')}
                          style={{ width: '100%', height: 36 }}
                          value={nmapApiPromptCategory}
                          onChange={handleNmapApiCategoryChange}
                          options={Object.entries(categoryMap).map(([k, v]) => ({ value: k, label: v.label || k }))}
                        />
                        <Select
                          allowClear
                          showSearch
                          placeholder={<span style={{ color: 'rgba(0,0,0,0.85)', fontWeight: 600, fontSize: 14 }}>{t('testlab.promptSelect')}</span>}
                          value={nmapApiPromptId}
                          onChange={async (id) => {
                            setNmapApiPromptId(id)
                            if (id) {
                              try {
                                const res = await promptApi.get(id)
                                if (res.success) {
                                  setPromptContent(res.template?.content || '')
                                  setPromptModalVisible(true)
                                }
                              } catch {}
                            }
                          }}
                          filterOption={(input, option) => (option?.label || '').toLowerCase().includes(input.toLowerCase())}
                          options={nmapApiPrompts.map(p => ({ value: p.id, label: p.name }))}
                          style={{ flex: 1, height: 40 }}
                        />
                      </Space>
                    )}
                  </div>
                </Space>
              </Card>
            </Col>
            <Col xs={24} lg={12}>
              <Card title={t('testlab.cardGenResult')} bordered={false}>
                {nmapApiGenerating ? (
                  <div style={{ padding: '24px 0', textAlign: 'center' }}>
                    <Spin size="large" />
                    <Text type="secondary" style={{ display: 'block', marginTop: 12 }}>{t('testlab.scanningApiSuggestions')}</Text>
                  </div>
                ) : nmapApiGenerated ? (
                  <div>
                    <Alert
                      message={t('testlab.apiTestSuggestions')}
                      description={
                        <div style={{ maxHeight: 400, overflow: 'auto', whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 13, lineHeight: 1.7 }}>
                          {nmapApiGenerated.split('\n').map((line, i) => (
                            <span key={i}>{line}<br /></span>
                          ))}
                        </div>
                      }
                      type="info"
                      showIcon
                      style={{ marginBottom: 16 }}
                    />
                    <Button
                      icon={<DownloadOutlined />}
                      onClick={() => {
                        const blob = new Blob([nmapApiGenerated], { type: 'text/plain;charset=utf-8' })
                        const url = URL.createObjectURL(blob)
                        const a = document.createElement('a')
                        a.href = url
                        a.download = `api_test_suggestions_${Date.now()}.md`
                        document.body.appendChild(a)
                        a.click()
                        document.body.removeChild(a)
                        URL.revokeObjectURL(url)
                      }}
                      block
                    >
                      {t('testlab.downloadSuggestionReport')}
                    </Button>
                  </div>
                ) : (
                  <Empty description={t('testlab.noGenResult')} />
                )}
                <div style={{ marginTop: 16 }}>
                  <Divider>{t('testlab.historyRecords')}</Divider>
                  <Table
                    dataSource={nmapApiReports}
                    rowKey="report_id"
                    size="small"
                    pagination={false}
                    locale={{ emptyText: t('testlab.noRecords') }}
                    columns={[
                      { title: t('testlab.target'), dataIndex: 'target', key: 'target', ellipsis: true },
                      { title: t('testlab.userName'), dataIndex: 'created_by_name', key: 'created_by_name', width: 100, align: 'center', render: name => <span style={{ color: '#666' }}>{name || '-'}</span> },
                      { title: t('testlab.time'), dataIndex: 'created_at', key: 'created_at', width: 140, render: t => t ? dayjs(t).format('MM-DD HH:mm') : '-' },
                      {
                        title: t('testlab.action'), key: 'action', width: 80,
                        render: (_, record) => (
                          <Space size={4}>
                            <Button size="small" type="link" onClick={async () => {
                              const res = await nmapApi.reportGet(record.report_id)
                              if (res.success) setNmapApiGenerated(res.report?.content || '')
                            }}>{t('testlab.view')}</Button>
                          </Space>
                        )
                      }
                    ]}
                  />
                </div>
              </Card>
            </Col>
          </Row>
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <HistoryOutlined style={{ color: '#fa8c16', marginRight: 6 }} />
              {t('testlab.tabJmeterBatch')}
            </span>
          }
          key="jmeter-batch"
        >
          <BatchHistoryPanel serviceType="jmeter" />
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <ThunderboltOutlined style={{ color: '#faad14', marginRight: 6 }} />
              {t('testlab.tabExecute')}
            </span>
          }
          key="execute"
        >
          <Row gutter={[16, 16]}>
            {/* ===== 左侧：执行配置 + 脚本库 ===== */}
            <Col xs={24} lg={8}>
              {/* 执行配置 */}
              <Card
                title={
                  <Space>
                    <RocketOutlined style={{ color: '#1890ff', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardExecConfig')}</span>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', marginBottom: 16 }}
                bodyStyle={{ padding: '16px 20px' }}
              >
                <Space direction="vertical" style={{ width: '100%' }} size="middle">
                  {/* 当前脚本 */}
                  <div>
                    <Text strong style={{ fontSize: 14 }}>{t('testlab.currentScript')}</Text>
                    <div style={{
                      marginTop: 8,
                      padding: '10px 14px',
                      background: generatedScript ? '#e6f7ff' : selectedScript ? '#f6ffed' : '#f5f5f5',
                      borderRadius: 8,
                      border: `1px solid ${generatedScript ? '#91d5ff' : selectedScript ? '#b7eb8f' : '#d9d9d9'}`,
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      minHeight: 44
                    }}>
                      {generatedScript ? (
                        <>
                          <FileTextOutlined style={{ color: '#1890ff', fontSize: 16 }} />
                          <Tag color="blue" style={{ fontSize: 13, fontWeight: 500 }}>
                            {generatedScript?.name?.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx') || '-'}
                          </Tag>
                          <Text type="secondary" style={{ fontSize: 12 }}>{t('testlab.aiGenerated')}</Text>
                        </>
                      ) : selectedScript ? (
                        <>
                          <FileSearchOutlined style={{ color: '#52c41a', fontSize: 16 }} />
                          <Tag color="green" style={{ fontSize: 13, fontWeight: 500 }}>
                            {selectedScript?.name?.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx') || '-'}
                          </Tag>
                          <Text type="secondary" style={{ fontSize: 12 }}>{t('testlab.scriptLibImport')}</Text>
                        </>
                      ) : (
                        <>
                          <InfoCircleOutlined style={{ color: '#bfbfbf', fontSize: 16 }} />
                          <Text type="secondary" style={{ fontSize: 13 }}>{t('testlab.noScriptSelectedHint')}</Text>
                        </>
                      )}
                    </div>
                  </div>

                  {/* 测试名称 */}
                  <div>
                    <Space style={{ width: '100%', justifyContent: 'space-between' }} align="center">
                      <Text strong style={{ fontSize: 14 }}>{t('testlab.jmeterTestName')}</Text>
                      <Button
                        type="link"
                        size="small"
                        icon={<SwapOutlined />}
                        onClick={() => setTestNameImportVisible(true)}
                        disabled={scripts.length === 0}
                        style={{ padding: 0, fontSize: 13 }}
                      >
                        {t('testlab.importFromScriptLib')}
                      </Button>
                    </Space>
                    <Input
                      placeholder={t('testlab.testNamePlaceholderExec')}
                      value={testName}
                      onChange={(e) => setTestName(e.target.value)}
                      style={{ marginTop: 8, borderRadius: 6, height: 36 }}
                      suffix={
                        <Tooltip title={t('testlab.selectScriptNameFromLib')}>
                          <Button
                            type="text"
                            size="small"
                            icon={<ArrowRightOutlined />}
                            onClick={() => setTestNameImportVisible(true)}
                            disabled={scripts.length === 0}
                            style={{ padding: '0 4px' }}
                          />
                        </Tooltip>
                      }
                    />
                  </div>

                  {/* 操作按钮 */}
                  <Space style={{ width: '100%' }} size={12}>
                    <Button
                      type="primary"
                      icon={<PlayCircleOutlined />}
                      onClick={handleExecuteTest}
                      loading={executing}
                      disabled={!generatedScript && !selectedScript}
                      block
                      size="large"
                      style={{
                        flex: 1,
                        borderRadius: 8,
                        height: 44,
                        fontSize: 15,
                        fontWeight: 600,
                        background: executing ? undefined : 'linear-gradient(135deg, #1890ff 0%, #36cfc9 100%)'
                      }}
                    >
                      {executing ? t('testlab.executing') : t('testlab.startTest')}
                    </Button>
                    {executing && (
                      <Button
                        danger
                        icon={<StopOutlined />}
                        onClick={handleStopTest}
                        size="large"
                        style={{ borderRadius: 8, height: 44, fontSize: 14 }}
                      >
                        {t('testlab.stop')}
                      </Button>
                    )}
                  </Space>
                </Space>
              </Card>

              {/* JMeter脚本库 */}
              <Card
                title={
                  <Space>
                    <CodeOutlined style={{ color: '#722ed1', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardJmeterScriptLib')}</span>
                    <Tag color="purple" style={{ fontSize: 12 }}>{scripts.length}</Tag>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
                bodyStyle={{ padding: '12px 16px 4px' }}
                extra={
                  <Tooltip title={t('testlab.refresh')}>
                    <Button shape="circle" icon={<ReloadOutlined />} size="small" onClick={() => fetchScripts(searchKeyword)} />
                  </Tooltip>
                }
              >
                <Input
                  prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
                  placeholder={t('testlab.searchScriptName')}
                  allowClear
                  size="small"
                  value={searchKeyword}
                  onChange={(e) => handleSearch(e.target.value)}
                  style={{ marginBottom: 10, borderRadius: 6 }}
                />
                {selectedRowKeys.length > 0 && (
                  <div style={{
                    marginBottom: 10,
                    padding: '8px 12px',
                    background: 'linear-gradient(90deg, #e6f7ff, #f0f5ff)',
                    border: '1px solid #91d5ff',
                    borderRadius: 8,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between'
                  }}>
                    <Space>
                      <CheckCircleOutlined style={{ color: '#1890ff', fontSize: 16 }} />
                      <span>{t('testlab.selectedPrefix')} <Text strong style={{ color: '#1890ff', fontSize: 14 }}>{selectedRowKeys.length}</Text> {t('testlab.scriptsCount')}</span>
                    </Space>
                    <Space size={8}>
                      <Button
                        size="small"
                        type="primary"
                        icon={<ImportOutlined />}
                        onClick={handleImportSelectedToExec}
                        style={{ borderRadius: 6 }}
                      >
                        {t('testlab.importToExecConfig')}
                      </Button>
                      <Button
                        size="small"
                        type="primary"
                        icon={<PlayCircleOutlined />}
                        loading={batchExecuting}
                        onClick={handleJmeterBatchExecute}
                        style={{ borderRadius: 6, background: '#52c41a', borderColor: '#52c41a' }}
                      >
                         {t('testlab.batchExecute')}
                       </Button>
                        <Button
                         size="small"
                         onClick={() => setSelectedRowKeys([])}
                         style={{ borderRadius: 6 }}
                       >
                         {t('testlab.cancelSelection')}
                       </Button>
                    </Space>
                  </div>
                )}
                <Table
                  dataSource={scripts}
                  columns={scriptColumns}
                  rowKey={(record) => record.script_id || record.name}
                  size="small"
                  rowSelection={{
                    selectedRowKeys,
                    onChange: (keys) => setSelectedRowKeys(keys),
                    preserveSelectedRowKeys: false,
                    selections: [
                      {
                        key: 'all',
                        text: t('testlab.selectAll'),
                        onSelect: (allKeys) => setSelectedRowKeys(allKeys)
                      }
                    ]
                  }}
                  pagination={{
                    pageSize: 5,
                    size: 'small',
                    showSizeChanger: false,
                    showTotal: (total) => t('testlab.totalItems', { total })
                  }}
                  scroll={{ y: 240 }}
                  locale={{ emptyText: <Empty description={t('testlab.noScripts')} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
                  style={{ borderRadius: 8 }}
                />
              </Card>
            </Col>

            {/* ===== 右侧：执行状态监控 ===== */}
            <Col xs={24} lg={16}>
              <Card
                title={
                  <Space>
                    <BarChartOutlined style={{ color: '#52c41a', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardExecStatusMonitor')}</span>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', height: '100%' }}
                bodyStyle={{ padding: '20px 24px' }}
              >
                {testStatus ? (
                  <Space direction="vertical" style={{ width: '100%' }} size="large">
                    {/* 步骤进度 */}
                    <div style={{ background: '#fafafa', padding: '16px 20px', borderRadius: 10 }}>
                      <Steps
                        current={getCurrentStep()}
                        status={testStatus.status === 'failed' ? 'error' : 'process'}
                        size="small"
                      >
                        <Step title={t('testlab.stepPrepare')} description={t('testlab.stepVerifyScriptDesc')} />
                        <Step title={t('testlab.stepExecute')} description={t('testlab.stepRunTestDesc')} />
                        <Step title={t('testlab.stepAnalyze')} description={t('testlab.stepExtractMetricsDesc')} />
                        <Step title={t('testlab.stepReport')} description={t('testlab.stepGenReportDesc')} />
                        <Step title={t('testlab.stepComplete')} description={t('testlab.stepTestEndDesc')} />
                      </Steps>
                    </div>

                    {/* 仪表盘 */}
                    <div style={{ textAlign: 'center', padding: '8px 0' }}>
                      <Progress
                        type="dashboard"
                        percent={testStatus.progress}
                        status={testStatus.status === 'failed' ? 'exception' : 'active'}
                        strokeColor={{
                          '0%': '#1890ff',
                          '100%': '#52c41a',
                        }}
                        strokeWidth={10}
                        width={180}
                      />
                      <Text type="secondary" style={{ display: 'block', marginTop: 8, fontSize: 13 }}>
                        {t('testlab.progressPercent', { progress: testStatus.progress })}
                      </Text>
                    </div>

                    {/* 状态提示 */}
                    <Alert
                      message={
                        <Space size={8}>
                          {getStatusConfig(t)[testStatus.status]?.icon}
                          <Text strong style={{ fontSize: 15 }}>{getStatusConfig(t)[testStatus.status]?.text}</Text>
                        </Space>
                      }
                      description={
                        <Text style={{ fontSize: 13 }}>{testStatus.message}</Text>
                      }
                      type={testStatus.status === 'failed' ? 'error' : testStatus.status === 'completed' ? 'success' : 'info'}
                      showIcon={false}
                      style={{ borderRadius: 8 }}
                    />

                    {/* 性能指标 */}
                    {testStatus.result && (
                      <Space direction="vertical" style={{ width: '100%' }} size="middle">
                        <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                          <Space><BarChartOutlined style={{ color: '#1890ff' }} />{t('testlab.performanceMetrics')}</Space>
                        </Divider>
                        <Table
                          dataSource={testStatus.result.metrics}
                          columns={[
                            { title: t('testlab.requestName'), dataIndex: 'name', key: 'name', ellipsis: true },
                            { title: t('testlab.avgResponseMs'), dataIndex: 'mean', key: 'mean', width: 110, align: 'center', render: v => <Tag color="blue">{v}</Tag> },
                            { title: t('testlab.requestCount'), dataIndex: 'count', key: 'count', width: 80, align: 'center' },
                            { title: t('testlab.errorRate'), dataIndex: 'error', key: 'error', width: 100, align: 'center', render: v => <Tag color={parseFloat(v) > 5 ? 'red' : 'green'}>{v}%</Tag> },
                            { title: t('testlab.p90Ms'), dataIndex: 'percentile90', key: 'p90', width: 90, align: 'center' },
                            { title: t('testlab.p95Ms'), dataIndex: 'percentile95', key: 'p95', width: 90, align: 'center' },
                          ]}
                          size="small"
                          pagination={false}
                          rowKey="name"
                          bordered
                          style={{ borderRadius: 8 }}
                          locale={{ emptyText: t('testlab.noMetricsData') }}
                        />

                        {/* AI 分析报告 */}
                        <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                          <Space><RobotOutlined style={{ color: '#722ed1' }} />{t('testlab.aiAnalysisReport')}</Space>
                        </Divider>
                        <div style={{
                          background: 'linear-gradient(135deg, #f6ffed 0%, #e6f7ff 100%)',
                          border: '1px solid #b7eb8f',
                          borderRadius: 10,
                          padding: 16,
                          maxHeight: 300,
                          overflow: 'auto'
                        }}>
                          <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordWrap: 'break-word', fontSize: 13, lineHeight: 1.6, color: '#262626' }}>
                            {testStatus.result.ai_report}
                          </pre>
                        </div>

                        {/* 下载报告 */}
                        <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                          <Space><FileZipOutlined style={{ color: '#faad14' }} />{t('testlab.downloadReport')}</Space>
                        </Divider>
                        <Space size={12}>
                          <Button
                            type="primary"
                            icon={<DownloadOutlined />}
                            href={reportApi.download(testStatus.test_id || '')}
                            size="large"
                            style={{ borderRadius: 8, height: 40, fontWeight: 500 }}
                          >
                            {t('testlab.downloadHtmlReport')}
                          </Button>
                          <Button
                            icon={<EyeOutlined />}
                            onClick={() => handleViewReport(testStatus.test_id || '')}
                            size="large"
                            style={{ borderRadius: 8, height: 40 }}
                          >
                            {t('testlab.onlinePreview')}
                          </Button>
                        </Space>
                      </Space>
                    )}
                  </Space>
                ) : batchId ? (
                  <BatchExecutePanel batchId={batchId} onStop={handleBatchStop} />
                ) : batchStatus ? (
                  <Space direction="vertical" style={{ width: '100%' }} size="large">
                    <div style={{ background: '#fafafa', padding: '16px 20px', borderRadius: 10 }}>
                      <Steps current={batchStatus.current} size="small" status={batchStatus.status === 'running' ? 'process' : 'finish'}>
                        {batchStatus.scripts?.slice(0, 5).map((_, i) => (
                          <Step key={i} title={`${i+1}`} description={batchStatus.results[i]?.status === 'completed' ? t('testlab.batchCompleted') : batchStatus.results[i]?.status === 'error' ? t('testlab.batchFailed') : i === batchStatus.current ? t('testlab.batchExecuting') : t('testlab.batchWaiting')} />
                        ))}
                        {batchStatus.total > 5 && <Step title="..." description={t('testlab.remaining', { count: batchStatus.total - 5 })} />}
                      </Steps>
                    </div>
                    <div style={{ textAlign: 'center', padding: '8px 0' }}>
                      <Progress percent={Math.round(batchStatus.current / batchStatus.total * 100)} status="active" strokeColor="#1890ff" />
                      <Text type="secondary" style={{ display: 'block', marginTop: 8, fontSize: 13 }}>
                        {t('testlab.batchProgress', { current: batchStatus.current, total: batchStatus.total })}
                      </Text>
                    </div>
                  </Space>
                ) : (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={
                      <Space direction="vertical" size="small">
                        <Text type="secondary" style={{ fontSize: 14 }}>{t('testlab.noRunningTest')}</Text>
                        <Text type="secondary" style={{ fontSize: 13 }}>{t('testlab.configureScriptHint')}</Text>
                      </Space>
                    }
                    style={{ padding: '40px 0' }}
                  >
                    <Button
                      type="primary"
                      icon={<ThunderboltOutlined />}
                      onClick={() => document.querySelector('[data-node-key="generate"]')?.click()}
                      size="large"
                      style={{ borderRadius: 8, height: 40, fontWeight: 500 }}
                    >
                      {t('testlab.goGenerateScript')}
                    </Button>
                  </Empty>
                )}
              </Card>
            </Col>
          </Row>
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <SearchOutlined style={{ color: '#52c41a', marginRight: 6 }} />
              {t('testlab.tabNmapGenerate')}
            </span>
          }
          key="nmap-generate"
        >
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <Card title={t('testlab.cardNmapScriptGen')} bordered={false}>
                <Space direction="vertical" style={{ width: '100%' }} size="large">
                  <div>
                    <Text strong>{t('testlab.scriptName')} <span style={{ color: '#ff4d4f' }}>*</span></Text>
                    <Input
                      placeholder={t('testlab.enterScriptName')}
                      value={nmapScriptName}
                      onChange={(e) => setNmapScriptName(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <div>
                    <Text strong>{t('testlab.scriptDescriptionOptional')}</Text>
                    <Input
                      placeholder={t('testlab.scriptDescPlaceholder')}
                      value={nmapScriptDescription}
                      onChange={(e) => setNmapScriptDescription(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <div>
                    <Text strong>{t('testlab.scanRequirement')}</Text>
                    <TextArea
                      rows={5}
                      placeholder={t('testlab.scanReqPlaceholder')}
                      value={nmapRequirement}
                      onChange={(e) => setNmapRequirement(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <Button
                    type="primary"
                    icon={<RobotOutlined />}
                    onClick={handleNmapGenerate}
                    loading={nmapGenerating}
                    block
                    size="large"
                  >
                    {nmapGenerating ? t('testlab.aiGenerating') : t('testlab.generateNmapScript')}
                  </Button>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                    <Space size={4}>
                      <Switch checked={nmapUseBuiltinPrompt} onChange={v => { setNmapUseBuiltinPrompt(v); if (!v) setNmapPromptId(null) }} size="small" />
                      <Text type="secondary" style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{t('testlab.builtinPrompt')}</Text>
                    </Space>
                    <Upload
                      accept=".nse,.lua,.txt"
                      showUploadList={false}
                      beforeUpload={(file) => {
                        const reader = new FileReader()
                        reader.onload = (e) => {
                          setNmapRequirement(e.target.result)
                          message.success(t('testlab.nmapImported', { name: file.name }))
                        }
                        reader.readAsText(file)
                        return false
                      }}
                      style={{ flex: 1 }}
                    >
                      <Button
                        icon={<UploadOutlined />}
                        block
                        style={{ borderRadius: 6, height: 40, fontSize: 14, color: 'rgba(0,0,0,0.85)' }}
                      >
                        {t('testlab.importRequirementFile')}
                      </Button>
                    </Upload>
                    {nmapUseBuiltinPrompt && (
                      <Space direction="vertical" size={4} style={{ width: '100%' }}>
                        <Select
                          allowClear
                          placeholder={t('testlab.selectCategoryPlaceholder')}
                          style={{ width: '100%', height: 36 }}
                          value={nmapPromptCategory}
                          onChange={handleNmapCategoryChange}
                          options={Object.entries(categoryMap).map(([k, v]) => ({ value: k, label: v.label || k }))}
                        />
                        <Select
                          allowClear
                          showSearch
                          placeholder={<span style={{ color: 'rgba(0,0,0,0.85)', fontWeight: 600, fontSize: 14 }}>{t('testlab.promptSelect')}</span>}
                          value={nmapPromptId}
                          onChange={async (id) => {
                            setNmapPromptId(id)
                            if (id) {
                              try {
                                const res = await promptApi.get(id)
                                if (res.success) {
                                  setPromptContent(res.template?.content || '')
                                  setPromptModalVisible(true)
                                }
                              } catch {}
                            }
                          }}
                          filterOption={(input, option) => (option?.label || '').toLowerCase().includes(input.toLowerCase())}
                          options={nmapPrompts.map(p => ({ value: p.id, label: p.name }))}
                          style={{ flex: 1, height: 40 }}
                        />
                      </Space>
                    )}
                  </div>
                </Space>
              </Card>
            </Col>

            <Col xs={24} lg={12}>
              <Card title={t('testlab.cardGenResult')} bordered={false}>
                {nmapGenerating ? (
                  <div style={{ padding: '24px 0' }}>
                    <Steps current={['thinking','parsing','saving'].indexOf(nmapGenStage)} size="small">
                      <Step title={t('testlab.stepAiAnalysis')} description={t('testlab.stepAnalyzingDesc')} />
                      <Step title={t('testlab.stepParseResponse')} description={t('testlab.stepParsingDesc')} />
                      <Step title={t('testlab.stepSaveScript')} description={t('testlab.stepSavingDesc')} />
                    </Steps>
                    <Text type="secondary" style={{ display: 'block', textAlign: 'center', marginTop: 12 }}>
                      {nmapGenStage === 'thinking' && <Spin size="small" />}
                      {nmapGenStage === 'thinking' ? t('testlab.aiAnalyzingProgress') : ''}
                      {nmapGenStage === 'parsing' ? t('testlab.parsingAiResponseProgress') : ''}
                      {nmapGenStage === 'saving' ? t('testlab.savingScriptProgress') : ''}
                    </Text>
                  </div>
                ) : nmapGenerated?.length > 0 ? (
                  <div>
                    <Alert
                      description={
                        <div>
                          <p style={{fontSize: 13, color: '#52c41a'}}><strong>{t('testlab.scriptNameLabel')}</strong> {nmapGenerated[0].name}</p>
                          <p style={{fontSize: 13, color: '#52c41a'}}><strong>{t('testlab.scriptPathLabel')}</strong> {nmapGenerated[0].path}</p>
                        </div>
                      }
                      type="success"
                      showIcon
                      style={{ marginBottom: 16 }}
                    />
                    <div style={{ background: '#f6ffed', padding: 12, borderRadius: 4, maxHeight: 200, overflow: 'auto' }}>
                      <pre style={{ margin: 0, fontSize: 11, fontFamily: 'monospace' }}>
                        {nmapGenerated[0].content?.substring(0, 600)}...
                      </pre>
                    </div>
                    <Button
                      type="primary"
                      icon={<ArrowRightOutlined />}
                      onClick={() => document.querySelector('[data-node-key="nmap-execute"]')?.click()}
                      block
                    >
                      {t('testlab.goToExecuteScan')}
                    </Button>
                    <Button
                      icon={<UploadOutlined />}
                      onClick={handleNmapImport}
                      block
                    >
                      {t('testlab.importScript')}
                    </Button>
                  </div>
                ) : (
                  <Empty description={t('testlab.noGenResult')} />
                )}
                <Divider style={{ fontSize: 12, color: '#999' }}>{t('testlab.recentNmapScripts')}</Divider>
                <List
                  size="small"
                  dataSource={nmapScripts.slice(0, 5)}
                  locale={{ emptyText: t('testlab.noRecords') }}
                  renderItem={(item) => (
                    <List.Item
                      actions={[
                        <Button size="small" type="link" onClick={async () => {
                          const res = await nmapApi.get(item.scan_id)
                          if (res.success) {
                            setNmapGenerated([res])
                            message.success(t('testlab.nmapScriptLoaded', { name: res.name || '' }))
                          }
                        }}>{t('testlab.view')}</Button>
                      ]}
                    >
                      <List.Item.Meta
                        title={<Text style={{ fontSize: 13 }}>{item.name || t('testlab.unnamed')}</Text>}
                        description={<Text type="secondary" style={{ fontSize: 11 }}>{item.created_at ? dayjs(item.created_at).format('MM-DD HH:mm') : '-'}</Text>}
                      />
                    </List.Item>
                  )}
                />
              </Card>
            </Col>

          </Row>
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <HistoryOutlined style={{ color: '#1890ff', marginRight: 6 }} />
              {t('testlab.tabNmapBatch')}
            </span>
          }
          key="nmap-batch"
        >
          <BatchHistoryPanel serviceType="nmap" />
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <PlayCircleOutlined style={{ color: '#fa541c', marginRight: 6 }} />
              {t('testlab.tabNmapExecute')}
            </span>
          }
          key="nmap-execute"
        >
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={8}>
              <Card
                title={
                  <Space>
                    <RocketOutlined style={{ color: '#1890ff', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardScanExec')}</span>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
                bodyStyle={{ padding: '16px 20px' }}
              >
                <Space direction="vertical" style={{ width: '100%' }} size="middle">
                  <div>
                    <Text strong style={{ fontSize: 14 }}>{t('testlab.currentScript')}</Text>
                    <div style={{
                      marginTop: 8,
                      padding: '10px 14px',
                      background: nmapGenerated?.length > 0 ? '#e6f7ff' : '#f5f5f5',
                      borderRadius: 8,
                      border: `1px solid ${nmapGenerated ? '#91d5ff' : '#d9d9d9'}`,
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      minHeight: 44
                    }}>
                      {nmapGenerated.length > 0 ? (
                        <>
                          <FileTextOutlined style={{ color: '#1890ff', fontSize: 16 }} />
                          <Tag color="blue" style={{ fontSize: 13, fontWeight: 500 }}>{nmapGenerated[0]?.name || nmapScriptName}</Tag>
                          <Text type="secondary" style={{ fontSize: 12 }}>{t('testlab.selectedPrefix')} {nmapGenerated.length > 1 ? t('testlab.plusMore', { count: nmapGenerated.length - 1 }) : ''}</Text>
                        </>
                      ) : (
                        <>
                          <InfoCircleOutlined style={{ color: '#bfbfbf', fontSize: 16 }} />
                          <Text type="secondary" style={{ fontSize: 13 }}>{t('testlab.noNmapScriptSelectedHint')}</Text>
                        </>
                      )}
                    </div>
                  </div>
                  {nmapGenerated.length > 1 && (
                    <div style={{ marginTop: 8, display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                      <Text type="secondary" style={{ fontSize: 12 }}>{t('testlab.selectedScripts')}</Text>
                      {nmapGenerated.map(s => (
                        <Tag
                          key={s.scan_id}
                          closable
                          onClose={() => handleRemoveNmapScript(s.scan_id)}
                          color="blue"
                        >{s.name}</Tag>
                      ))}
                    </div>
                  )}
                  <div style={{ marginTop: 12 }}>
                    <Text strong style={{ fontSize: 14 }}>{t('testlab.nmapTestName')}</Text>
                    <Input
                      placeholder={t('testlab.enterTestNameNmap')}
                      value={nmapScriptName}
                      onChange={(e) => setNmapScriptName(e.target.value)}
                      style={{ marginTop: 8, marginBottom: 12 }}
                    />
                  </div>
                  <div>
                    <Space style={{ marginBottom: 8, flexWrap: 'wrap' }}>
                      <Radio.Group
                        value={nmapReportMode}
                        onChange={e => setNmapReportMode(e.target.value)}
                        size="small"
                      >
                        <Radio.Button value="standard">{t('testlab.nseStandardReport')}</Radio.Button>
                        <Radio.Button value="prompt">{t('testlab.promptCustomReport')}</Radio.Button>
                      </Radio.Group>
                      {nmapReportMode === 'prompt' && (
                        <Select
                          allowClear
                          showSearch
                          placeholder={t('testlab.selectPromptTemplate')}
                          value={nmapReportPromptId}
                          onChange={setNmapReportPromptId}
                          filterOption={(input, option) => (option?.label || '').toLowerCase().includes(input.toLowerCase())}
                          options={nmapPrompts.map(p => ({ value: p.id, label: p.name }))}
                          style={{ minWidth: 200, height: 32 }}
                        />
                      )}
                    </Space>
                    <Text strong style={{ fontSize: 14 }}>{t('testlab.scanTarget')}</Text>
                    <Input
                      placeholder={t('testlab.scanTargetExample')}
                      value={nmapTarget}
                      onChange={(e) => setNmapTarget(e.target.value)}
                      style={{ marginTop: 8, borderRadius: 6, height: 36 }}
                    />
                  </div>
                  <Space style={{ width: '100%' }} size={12}>
                    <Button
                      type="primary"
                      icon={<PlayCircleOutlined />}
                      onClick={handleNmapExecute}
                      loading={nmapExecuting}
                      disabled={!nmapTarget.trim() || nmapGenerated.length === 0}
                      block
                      size="large"
                      style={{
                        flex: 1,
                        borderRadius: 8,
                        height: 44,
                        fontSize: 15,
                        fontWeight: 600,
                        background: nmapExecuting ? undefined : 'linear-gradient(135deg, #1890ff 0%, #36cfc9 100%)'
                      }}
                    >
                      {nmapExecuting ? t('testlab.scanning') : t('testlab.startScan')}
                    </Button>
                    {nmapExecuting && (
                      <Button
                        danger
                        icon={<StopOutlined />}
                        onClick={handleNmapStop}
                        size="large"
                        style={{ borderRadius: 8, height: 44, fontSize: 14 }}
                      >
                        {t('testlab.stopScan')}
                      </Button>
                    )}
                  </Space>
                </Space>
              </Card>

              <Card
                id="nmap-exec-library"
                title={
                  <Space>
                    <CodeOutlined style={{ color: '#722ed1', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardNmapScriptLib')}</span>
                    <Tag color="purple">{nmapScripts.length}</Tag>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', marginTop: 16 }}
                bodyStyle={{ padding: '12px 16px 4px' }}
                extra={
                  <Tooltip title={t('testlab.refresh')}>
                    <Button shape="circle" icon={<ReloadOutlined />} size="small" onClick={() => fetchNmapScripts()} />
                  </Tooltip>
                }
              >
                {nmapSelectedKeys.length > 0 && (
                  <div style={{
                    marginBottom: 10,
                    padding: '8px 12px',
                    background: 'linear-gradient(90deg, #e6f7ff, #f0f5ff)',
                    border: '1px solid #91d5ff',
                    borderRadius: 8,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between'
                  }}>
                    <Space>
                      <CheckCircleOutlined style={{ color: '#1890ff', fontSize: 16 }} />
                      <span>{t('testlab.selectedPrefix')} <Text strong style={{ color: '#1890ff', fontSize: 14 }}>{nmapSelectedKeys.length}</Text> {t('testlab.scriptsCount')}</span>
                    </Space>
                    <Space size={8}>
                      <Button size="small" type="primary" onClick={() => {
                        let selected = null
                        if (nmapSelectedKeys.length > 0) {
                          selected = nmapScripts.find(s => s.scan_id == nmapSelectedKeys[0])
                        }
                        if (selected) {
                          setNmapGenerated([selected])
                          setNmapScriptName(selected.name)
                          message.success(t('testlab.nmapImported', { name: selected.name }))
                          setNmapSelectedKeys([])
                        }
                      }}>
                        {t('testlab.confirmImport')}
                      </Button>
                      <Button size="small" type="primary" icon={<PlayCircleOutlined />} loading={batchExecuting} onClick={handleNmapBatchExecute} style={{ borderRadius: 6, background: '#52c41a', borderColor: '#52c41a' }}>
                        {t('testlab.batchExecute')}
                      </Button>
                    </Space>
                  </div>
                )}
                <Table
                  dataSource={nmapScripts}
                  rowKey="scan_id"
                  size="small"
                  rowSelection={{
                    selectedRowKeys: nmapSelectedKeys,
                    onChange: setNmapSelectedKeys,
                    type: 'checkbox'
                  }}
                  pagination={{ pageSize: 5, size: 'small', showSizeChanger: false, showTotal: (total) => t('testlab.totalItems', { total }) }}
                  locale={{ emptyText: <Empty description={t('testlab.noScripts')} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
                  columns={[
                    { title: t('testlab.scriptName'), dataIndex: 'name', key: 'name', ellipsis: true },
                    { title: t('testlab.description'), dataIndex: 'description', key: 'description', width: 200, ellipsis: true, render: v => <span style={{ color: '#999' }}>{v || '-'}</span> },
                    { title: 'ID', dataIndex: 'scan_id', key: 'scan_id', width: 140, ellipsis: true, render: v => <span style={{fontSize:11,color:'#999'}}>{v||'-'}</span> },
                    { title: t('testlab.time'), dataIndex: 'created_at', key: 'created_at', width: 130, align: 'center', render: t => <span style={{ color: '#666', fontSize: 12 }}>{t ? dayjs(t).format('MM-DD HH:mm') : '-'}</span>, defaultSortOrder: 'descend', sorter: (a, b) => new Date(b.created_at) - new Date(a.created_at) },
                    { title: t('testlab.user'), dataIndex: 'created_by_name', key: 'created_by_name', width: 90, align: 'center', render: n => <span style={{ color: '#666' }}>{n || '-'}</span> },
                    {
                      title: t('testlab.action'), key: 'action', width: 100,
                      render: (_, record) => (
                        <Space size={4}>
                          <Button size="small" type="link" onClick={() => { setNmapGenerated([record]); setNmapScriptName(record.name); message.success(t('testlab.nmapScriptSelected', { name: record.name })) }}>
                            {t('testlab.select')}
                          </Button>
                          <Popconfirm title={t('testlab.confirmDelete')} onConfirm={() => handleNmapDelete(record.scan_id)}>
                            <Button size="small" type="link" danger>{t('testlab.delete')}</Button>
                          </Popconfirm>
                        </Space>
                      )
                    }
                  ]}
                />
              </Card>
            </Col>

            <Col xs={24} lg={16}>
              <Card
                title={
                  <Space>
                    <FileSearchOutlined style={{ color: '#fa541c', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('testlab.cardScanExecStatus')}</span>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', height: '100%' }}
                bodyStyle={{ padding: '20px 24px' }}
              >
                {batchStatus?.status === 'running' ? (
                  <Space direction="vertical" style={{ width: '100%' }} size="large">
                    <div style={{ background: '#fafafa', padding: '16px 20px', borderRadius: 10 }}>
                      <Steps current={batchStatus.current} size="small" status="process">
                        {batchStatus.scripts?.slice(0, 5).map((_, i) => (
                          <Step key={i} title={`#${i+1}`} description={batchStatus.results[i]?.status === 'completed' ? t('testlab.batchCompletedIcon') : batchStatus.results[i]?.status === 'error' ? t('testlab.batchFailedIcon') : i === batchStatus.current ? t('testlab.batchExecutingIcon') : '⏸'} />
                        ))}
                        {batchStatus.total > 5 && <Step title="..." description={`+${batchStatus.total - 5}`} />}
                      </Steps>
                    </div>
                    <div style={{ textAlign: 'center' }}>
                      <Progress percent={Math.round(batchStatus.current / batchStatus.total * 100)} status="active" strokeColor="#1890ff" />
                      <Text type="secondary" style={{ display: 'block', marginTop: 4 }}>{t('testlab.batchProgress', { current: batchStatus.current, total: batchStatus.total })}</Text>
                    </div>
                    <div style={{ textAlign: 'center' }}>
                      <Button danger icon={<StopOutlined />} onClick={async () => {
                        if (batchStatus.batch_id) {
                          await nmapApi.batchStop(batchStatus.batch_id)
                          message.info(t('testlab.stopped'))
                          setBatchStatus(null)
                          setBatchExecuting(false)
                        }
                      }}>{t('testlab.stop')}</Button>
                    </div>
                  </Space>
                ) : nmapExecStatus ? (
                  <Space direction="vertical" style={{ width: '100%' }} size="large">
                    {/* 步骤进度 */}
                    <div style={{ background: '#fafafa', padding: '16px 20px', borderRadius: 10 }}>
                      <Steps
                        current={
                          nmapExecStatus.status === 'running' ? 1 :
                          nmapExecStatus.status === 'completed' ? (nmapExecStatus.result?.ai_status === 'analyzing' ? 2 : 3) :
                          nmapExecStatus.status === 'stopped' ? 1 :
                          nmapExecStatus.status === 'failed' ? 3 :
                          nmapExecStatus.status === 'timeout' ? 1 :
                          nmapExecStatus.status === 'error' ? 1 : 0
                        }
                        status={nmapExecStatus.status === 'failed' || nmapExecStatus.status === 'timeout' || nmapExecStatus.status === 'error' ? 'error' : nmapExecStatus.status === 'stopped' ? 'error' : 'process'}
                        size="small"
                      >
                        <Step title={t('testlab.stepVerify')} description={t('testlab.stepVerifyScriptDesc')} />
                        <Step title={t('testlab.stepExecute')} description={t('testlab.stepRunScanDesc')} />
                        <Step title={t('testlab.stepAnalyze')} description={t('testlab.stepAnalyzeResultDesc')} />
                        <Step title={t('testlab.stepComplete')} description={t('testlab.stepScanEndDesc')} />
                      </Steps>
                    </div>

                    {/* 进度环 */}
                    <div style={{ textAlign: 'center', padding: '8px 0' }}>
                      <Progress
                        type="dashboard"
                        percent={nmapExecStatus.progress ?? 0}
                        status={nmapExecStatus.status === 'failed' || nmapExecStatus.status === 'stopped' ? 'exception' : nmapExecStatus.status === 'completed' ? 'success' : 'active'}
                        strokeColor={{
                          '0%': '#1890ff',
                          '100%': '#52c41a',
                        }}
                        strokeWidth={10}
                        width={180}
                      />
                      <Text type="secondary" style={{ display: 'block', marginTop: 8, fontSize: 13 }}>
                        {nmapExecStatus.result?.ai_status === 'analyzing' ? t('testlab.analyzingLabel') : nmapExecStatus.status === 'completed' && nmapExecStatus.result?.ai_analysis ? '100%' : nmapExecStatus.status === 'running' ? t('testlab.inProgress') : '100%'} 
                      </Text>
                    </div>

                    {/* 状态提示 */}
                    <Alert
                      message={
                        <Space size={8}>
                          {nmapExecStatus.result?.ai_status === 'analyzing' ? <LoadingOutlined spin /> :
                           nmapExecStatus.status === 'completed' ? <CheckCircleOutlined /> :
                           nmapExecStatus.status === 'failed' || nmapExecStatus.status === 'stopped' || nmapExecStatus.status === 'timeout' || nmapExecStatus.status === 'error' ? <CloseCircleOutlined /> :
                           <LoadingOutlined spin />}
                          <Text strong style={{ fontSize: 15 }}>
                            {nmapExecStatus.result?.ai_status === 'analyzing' ? t('testlab.aiSecurityAnalyzing') :
                             nmapExecStatus.status === 'completed' ? t('testlab.scanCompletedMsg') : 
                             nmapExecStatus.status === 'stopped' ? t('testlab.scanStoppedMsg') :
                             nmapExecStatus.status === 'failed' ? t('testlab.scanFailedMsg') :
                             nmapExecStatus.status === 'timeout' ? t('testlab.scanTimeoutMsg') :
                             nmapExecStatus.status === 'error' ? t('testlab.scanErrorMsg') : t('testlab.scanExecuting')}
                          </Text>
                        </Space>
                      }
                      description={<Text style={{ fontSize: 13 }}>{nmapExecStatus.message}</Text>}
                      type={nmapExecStatus.status === 'failed' || nmapExecStatus.status === 'stopped' || nmapExecStatus.status === 'timeout' || nmapExecStatus.status === 'error' ? 'error' : nmapExecStatus.status === 'completed' ? 'success' : 'info'}
                      showIcon={false}
                      style={{ borderRadius: 8 }}
                    />

                    {/* 扫描结果详情 */}
                    {nmapExecStatus.result && (nmapExecStatus.status === 'completed' || nmapExecStatus.status === 'failed') && (
                      <Space direction="vertical" style={{ width: '100%' }} size="middle">
                        {/* 扫描输出 */}
                        <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                          <Space><CodeOutlined style={{ color: '#1890ff' }} />{t('testlab.scanOutput')}</Space>
                        </Divider>
                        <div style={{
                          background: '#1e1e1e',
                          borderRadius: 8,
                          padding: 16,
                          maxHeight: 260,
                          overflow: 'auto'
                        }}>
                          <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all', fontSize: 12, lineHeight: 1.5, color: '#d4d4d4' }}>
                            {nmapExecStatus.result.stdout || nmapExecStatus.result.error || t('testlab.noOutput')}
                          </pre>
                        </div>

                        {/* 错误信息 */}
                        {nmapExecStatus.result.stderr && (
                          <>
                            <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                              <Space><CloseCircleOutlined style={{ color: '#f5222d' }} />{t('testlab.errorInfo')}</Space>
                            </Divider>
                            <div style={{
                              background: '#fff1f0',
                              border: '1px solid #ffa39e',
                              borderRadius: 8,
                              padding: 16,
                              maxHeight: 200,
                              overflow: 'auto'
                            }}>
                              <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all', fontSize: 12, lineHeight: 1.5, color: '#cf1322' }}>
                                {nmapExecStatus.result.stderr}
                              </pre>
                            </div>
                          </>
                        )}

                        {/* AI 安全分析 */}
                        {nmapExecStatus.result.ai_analysis && (
                          <>
                            <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                              <Space><RobotOutlined style={{ color: '#722ed1' }} />{t('testlab.aiSecurityAnalysis')}</Space>
                            </Divider>
                            <div style={{
                              background: 'linear-gradient(135deg, #f6ffed 0%, #e6f7ff 100%)',
                              border: '1px solid #b7eb8f',
                              borderRadius: 10,
                              padding: 16,
                              maxHeight: 300,
                              overflow: 'auto'
                            }}>
                              <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordWrap: 'break-word', fontSize: 13, lineHeight: 1.6, color: '#262626' }}>
                                {nmapExecStatus.result.ai_analysis}
                              </pre>
                            </div>
                          </>
                        )}

                        {/* JMeter 测试建议 */}
                        {nmapExecStatus.result.jmeter_suggestions?.length > 0 && (
                          <>
                            <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                              <Space><ThunderboltOutlined style={{ color: '#faad14' }} />{t('testlab.jmeterTestSuggestions')}</Space>
                            </Divider>
                            <div style={{
                              background: 'linear-gradient(135deg, #fff7e6 0%, #fffbe6 100%)',
                              border: '1px solid #ffd591',
                              borderRadius: 8,
                              padding: '12px 16px',
                              maxHeight: 240,
                              overflow: 'auto'
                            }}>
                              <ul style={{ margin: 0, paddingLeft: 20 }}>
                                {nmapExecStatus.result.jmeter_suggestions.slice(0, 5).map((s, i) => (
                                  <li key={i} style={{ fontSize: 13, marginBottom: 4 }}>
                                    {s.service}@{s.host}:{s.port} - {s.jmeter_test?.description}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          </>
                        )}

                        {/* 下载报告 */}
                        {nmapExecStatus.status === 'completed' && (
                          <>
                            <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                              <Space><DownloadOutlined style={{ color: '#52c41a' }} />{t('testlab.downloadReport')}</Space>
                            </Divider>
                            <Space size={12}>
                              <Button
                                type="primary"
                                icon={<DownloadOutlined />}
                                onClick={() => {
                                  const content = [
                                    t('testlab.nmapScanResultHeader'),
                                    `${t('testlab.target')}: ${nmapExecStatus.result.target || ''}`,
                                    `${t('testlab.statusLabel')}: ${nmapExecStatus.status}`,
                                    `\n--- STDOUT ---\n${nmapExecStatus.result.stdout || ''}`,
                                    nmapExecStatus.result.xml_result ? `\n--- XML ---\n${nmapExecStatus.result.xml_result}` : ''
                                  ].join('\n')
                                  const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
                                  const url = URL.createObjectURL(blob)
                                  const a = document.createElement('a')
                                  a.href = url
                                  a.download = `nmap_scan_${nmapExecStatus.result.target || 'result'}_${Date.now()}.txt`
                                  document.body.appendChild(a)
                                  a.click()
                                  document.body.removeChild(a)
                                  URL.revokeObjectURL(url)
                                }}
                                size="large"
                                style={{ borderRadius: 8, height: 40, fontWeight: 500 }}
                              >
                                {t('testlab.downloadScanReport')}
                              </Button>
                              <Button
                                icon={<FileTextOutlined />}
                                onClick={() => {
                                  const content = nmapExecStatus.result.stdout || nmapExecStatus.result.error || ''
                                  const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
                                  const url = URL.createObjectURL(blob)
                                  const a = document.createElement('a')
                                  a.href = url
                                  a.download = `nmap_output_${Date.now()}.txt`
                                  document.body.appendChild(a)
                                  a.click()
                                  document.body.removeChild(a)
                                  URL.revokeObjectURL(url)
                                }}
                                size="large"
                                style={{ borderRadius: 8, height: 40 }}
                              >
                                {t('testlab.downloadRawOutput')}
                              </Button>
                              {nmapExecStatus.result.ai_analysis && (
                                <Button
                                  icon={<FileTextOutlined />}
                                  onClick={() => {
                                    const blob = new Blob([nmapExecStatus.result.ai_analysis], { type: 'text/plain;charset=utf-8' })
                                    const url = URL.createObjectURL(blob)
                                    const a = document.createElement('a')
                                    a.href = url
                                    a.download = `ai_analysis_${Date.now()}.txt`
                                    document.body.appendChild(a)
                                    a.click()
                                    document.body.removeChild(a)
                                    URL.revokeObjectURL(url)
                                  }}
                                  size="large"
                                  style={{ borderRadius: 8, height: 40 }}
                                >
                                  {t('testlab.downloadAiAnalysisReport')}
                                </Button>
                              )}
                            </Space>
                          </>
                        )}
                      </Space>
                    )}
                  </Space>
                ) : (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={
                      <Space direction="vertical" size="small">
                        <Text type="secondary" style={{ fontSize: 14 }}>{t('testlab.noScanTask')}</Text>
                        <Text type="secondary" style={{ fontSize: 13 }}>{t('testlab.configureScanHint')}</Text>
                      </Space>
                    }
                    style={{ padding: '40px 0' }}
                  >
                    <Button
                      type="primary"
                      onClick={() => document.querySelector('[data-node-key="nmap-generate"]')?.click()}
                      size="large"
                      style={{ borderRadius: 8, height: 40, fontWeight: 500 }}
                    >
                      {t('testlab.goGenerateScript')}
                    </Button>
                  </Empty>
                )}
              </Card>
            </Col>
          </Row>
        </TabPane>

        <Modal
          title={t('testlab.importNmapScript')}
          open={nmapImportVisible}
          onOk={handleNmapImportOk}
          onCancel={() => { setNmapImportVisible(false); setNmapImportContent('') }}
          okText={t('testlab.confirmImport')}
        >
          <TextArea
            rows={10}
            placeholder={t('testlab.pasteNseContent')}
            value={nmapImportContent}
            onChange={(e) => setNmapImportContent(e.target.value)}
            style={{ fontFamily: 'monospace' }}
          />
      </Modal>

      <Modal
          open={nmapImportDialogVisible}
          onOk={handleConfirmNmapImport}
          onCancel={() => setNmapImportDialogVisible(false)}
          okText={t('testlab.confirmImport')}
          title={t('testlab.importFromScriptLib')}
          width={700}
        >
          <div style={{ marginBottom: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ color: '#888', fontSize: 13 }}>{t('testlab.nmapImportSummary', { total: nmapScripts.length, selected: nmapImportSelectedKeys.length })}</span>
            <Button size="small" onClick={handleNmapImportSelectAll}>
              {nmapImportSelectedKeys.length === nmapScripts.length ? t('testlab.deselectAll') : t('testlab.selectAllBtn')}
            </Button>
          </div>
          <Table
            rowKey="scan_id"
            size="small"
            dataSource={nmapScripts}
            columns={[
               { title: t('testlab.scriptName'), dataIndex: 'name', key: 'name' },
               { title: t('testlab.createTime'), dataIndex: 'created_at', key: 'created_at', render: t => t ? new Date(t).toLocaleString() : '-' }
             ]}
            rowSelection={{
              selectedRowKeys: nmapImportSelectedKeys,
              onChange: (keys) => setNmapImportSelectedKeys(keys)
            }}
            pagination={{ pageSize: 8 }}
            scroll={{ y: 320 }}
          />
          {nmapImportSelectedKeys.length > 0 && (
            <div style={{ marginTop: 12 }}>
              <span style={{ color: '#888', fontSize: 12 }}>{t('testlab.selectedScripts')}</span>
              <div style={{ marginTop: 6, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {nmapScripts.filter(s => nmapImportSelectedKeys.includes(s.scan_id)).map(s => (
                  <Tag key={s.scan_id}>{s.name}</Tag>
                ))}
              </div>
            </div>
          )}
        </Modal>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <MessageOutlined style={{ color: '#722ed1', marginRight: 6 }} />
              {t('testlab.tabChat')}
            </span>
          }
          key="chat"
        >
          <ChatPanel serviceType="jmeter" />
        </TabPane>
      </Tabs>

      <Modal
        title={
          <Space>
            <SwapOutlined />
            <span>{t('testlab.importTestNameFromLib')}</span>
          </Space>
        }
        open={testNameImportVisible}
        onCancel={() => { setTestNameImportVisible(false); setTestNameSelectedKeys([]) }}
        width={600}
        footer={[
          <Button key="cancel" onClick={() => { setTestNameImportVisible(false); setTestNameSelectedKeys([]) }}>
            {t('testlab.cancel')}
          </Button>,
          <Button
            key="import"
            type="primary"
            icon={<ImportOutlined />}
            disabled={testNameSelectedKeys.length === 0}
            onClick={() => handlePickTestNameFromLibrary(testNameSelectedKeys[0])}
          >
            {t('testlab.importToExecConfig')}
          </Button>
        ]}
      >
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <Text type="secondary">{t('testlab.importTestNameHint')}</Text>
          <Table
            dataSource={scripts}
            columns={[
              {
                title: t('testlab.scriptName'),
                dataIndex: 'name',
                key: 'name',
                ellipsis: true,
                render: (text) => text?.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx')?.replace('.jmx', '') || '-'
              },
              {
                title: t('testlab.modifyTime'),
                dataIndex: 'modified',
                key: 'modified',
                width: 150,
                render: (time) => dayjs(time).format('MM-DD HH:mm')
              }
            ]}
            rowKey={(record) => record.script_id || record.name}
            size="small"
            rowSelection={{
              type: 'radio',
              selectedRowKeys: testNameSelectedKeys,
              onChange: (keys) => setTestNameSelectedKeys(keys)
            }}
            pagination={{ pageSize: 6, size: 'small', showSizeChanger: false }}
            scroll={{ y: 300 }}
            locale={{ emptyText: <Empty description={t('testlab.noScripts')} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
          />
        </Space>
      </Modal>

      <Modal
        title={t('testlab.scriptContent')}
        open={scriptModalVisible}
        onCancel={() => setScriptModalVisible(false)}
        width={900}
        footer={[
          <Button key="close" onClick={() => setScriptModalVisible(false)}>
            {t('testlab.close')}
          </Button>
        ]}
      >
        {selectedScript && (
          <div style={{ background: '#f5f5f5', padding: 16, borderRadius: 4, maxHeight: 600, overflow: 'auto' }}>
            <pre style={{ margin: 0, fontSize: 12 }}>
              {selectedScript.content || t('testlab.loading')}
            </pre>
          </div>
        )}
      </Modal>

      <Modal
        title={
          <Space>
            <UploadOutlined />
            <span>{t('testlab.importJmeterScript')}</span>
          </Space>
        }
        open={importModalVisible}
        onCancel={() => {
          setImportModalVisible(false)
          setImportContent('')
        }}
        width={700}
        footer={null}
      >
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <Card size="small" title={t('testlab.methodUploadFile')} style={{ background: '#fafafa' }}>
            <Upload
              accept=".jmx"
              showUploadList={false}
              beforeUpload={handleImportFile}
            >
              <Button icon={<UploadOutlined />} loading={importing} block>
                {importing ? t('testlab.importing') : t('testlab.selectJmxFile')}
              </Button>
            </Upload>
            <div style={{ marginTop: 8, fontSize: 12, color: '#999' }}>
              {t('testlab.jmxSupportTip')}
            </div>
          </Card>

          <Divider style={{ margin: '12px 0' }}>{t('testlab.or')}</Divider>

          <Card size="small" title={t('testlab.methodPasteContent')} style={{ background: '#fafafa' }}>
            <TextArea
              rows={10}
              placeholder={t('testlab.pasteXmlContent')}
              value={importContent}
              onChange={(e) => setImportContent(e.target.value)}
              style={{ fontFamily: 'monospace', fontSize: 12 }}
            />
            <Button
              type="primary"
              icon={<ImportOutlined />}
              onClick={handleImportContent}
              loading={importing}
              disabled={!importContent.trim()}
              style={{ marginTop: 12 }}
              block
            >
              {importing ? t('testlab.importing') : t('testlab.confirmImport')}
            </Button>
          </Card>
        </Space>
      </Modal>

      <Modal
        title={t('testlab.reportPreview')}
        open={reportModalVisible}
        onCancel={() => setReportModalVisible(false)}
        width="90%"
        style={{ top: 20 }}
        footer={[
          <Button key="close" onClick={() => setReportModalVisible(false)}>
            {t('testlab.close')}
          </Button>
        ]}
      >
        <div
          dangerouslySetInnerHTML={{ __html: reportContent }}
          style={{ maxHeight: '70vh', overflow: 'auto' }}
        />
      </Modal>

      <Modal
        title={t('testlab.promptContentPreview')}
        open={promptModalVisible}
        onCancel={() => setPromptModalVisible(false)}
        width="80%"
        style={{ top: 20 }}
        footer={[
          <Button key="close" onClick={() => setPromptModalVisible(false)}>{t('testlab.close')}</Button>
        ]}
      >
        <pre style={{ maxHeight: '65vh', overflow: 'auto', whiteSpace: 'pre-wrap', wordBreak: 'break-word', background: '#f5f5f5', padding: 16, borderRadius: 8, fontSize: 13, lineHeight: 1.6 }}>
          {promptContent}
        </pre>
      </Modal>
    </div>
  )
}

export default TestLab