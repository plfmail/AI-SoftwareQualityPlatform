import React, { useState, useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Row, Col, Card, Input, Button, Steps, Spin, Alert, Tag, Progress,
  Table, Modal, message, Empty, Tabs, Tooltip, Space, Divider, Typography,
  Popconfirm, Upload, Select, Statistic, Switch
} from 'antd'
import {
  RobotOutlined, PlayCircleOutlined, FileTextOutlined,
  DownloadOutlined, EyeOutlined, LoadingOutlined,
  CheckCircleOutlined, CloseCircleOutlined, ThunderboltOutlined,
  CodeOutlined, DatabaseOutlined, StopOutlined,
  ImportOutlined, ExportOutlined, DeleteOutlined,
  SearchOutlined, UploadOutlined, ReloadOutlined,
  SwapOutlined, ArrowRightOutlined,
  SearchOutlined as SearchIcon,
  BarChartOutlined, FileSearchOutlined, FileZipOutlined,
  RocketOutlined, InfoCircleOutlined, PlusOutlined, MessageOutlined
} from '@ant-design/icons'
import { scriptApi, executeApi, reportApi, PyunitApi, playwrightApi, promptApi } from '../services/api'
import ChatPanel from '../components/ChatPanel'
import PytestBatchPanel from '../components/PytestBatchPanel'
import PlaywrightBatchPanel from '../components/PlaywrightBatchPanel'
import io from 'socket.io-client'
import dayjs from 'dayjs'

// 迁移: 仅首次加载清除旧的 key
try {
  if (!localStorage.getItem('Playwright_ai_migrated')) {
    localStorage.removeItem('Playwright_ai_generatedScript')
    localStorage.removeItem('Playwright_ai_selectedScript')
    localStorage.setItem('Playwright_ai_migrated', '1')
  }
} catch (e) {}

const { TextArea } = Input
const { Step } = Steps
const { TabPane } = Tabs
const { Title, Text } = Typography

const PERSIST_KEYS = ['requirement', 'scriptName', 'testName', 'generatedScript', 'selectedScript', 'searchKeyword', 'currentTest', 'testStatus', 'executing', 'generating', 'genStage', 'streamContent', 'PyunitRequirement', 'PyunitScriptName', 'PyunitGenerated', 'PyunitExecuting', 'PyunitExecStatus']

const saveAllToStorage = (state) => {
  try {
    PERSIST_KEYS.forEach(key => {
      if (state[key] !== undefined) {
        localStorage.setItem(`Playwright_ai_${key}`, JSON.stringify(state[key]))
      }
    })
  } catch (error) {
    console.warn('Batch save state failed:', error)
  }
}

const loadAllFromStorage = () => {
  const state = {}
  PERSIST_KEYS.forEach(key => {
    try {
      const val = localStorage.getItem(`Playwright_ai_${key}`)
      if (val !== null) {
        state[key] = JSON.parse(val)
      }
    } catch (e) {
    }
  })
  return state
}

const clearAllStorage = () => {
  PERSIST_KEYS.forEach(key => {
    localStorage.removeItem(`Playwright_ai_${key}`)
  })
}

// statusConfig moved inside component

function TestLab() {
  const { t } = useTranslation()
  const statusConfig = {
    pending: { color: 'default', text: t('playwright.dashboard.statusPending'), icon: <LoadingOutlined /> },
    validating: { color: 'processing', text: t('playwright.dashboard.statusValidating'), icon: <LoadingOutlined spin /> },
    running: { color: 'processing', text: t('playwright.dashboard.statusRunning'), icon: <LoadingOutlined spin /> },
    analyzing: { color: 'warning', text: t('playwright.dashboard.statusAnalyzing'), icon: <LoadingOutlined spin /> },
    reporting: { color: 'warning', text: t('playwright.dashboard.statusReporting'), icon: <LoadingOutlined spin /> },
    completed: { color: 'success', text: t('playwright.dashboard.statusCompleted'), icon: <CheckCircleOutlined /> },
    failed: { color: 'error', text: t('playwright.dashboard.statusFailed'), icon: <CloseCircleOutlined /> },
    stopped: { color: 'warning', text: t('playwright.dashboard.statusStopped'), icon: <StopOutlined /> }
  }
  const savedState = useRef(loadAllFromStorage()).current

  const [requirement, setRequirement] = useState(savedState.requirement || '')
  const [reqTableData, setReqTableData] = useState([])
  const [reqTableVisible, setReqTableVisible] = useState(false)
  const [scriptName, setScriptName] = useState(savedState.scriptName || '')
  // 从缓存恢复生成状态：如果之前正在生成中，清掉旧脚本，避免误显"上一个成功"
  const [generating, setGenerating] = useState(() => {
    if (savedState.generating) {
      // 页面跳转导致异步请求丢失，加载后自动重置，并尝试恢复
      setTimeout(async () => {
        setGenerating(false)
        setGenStage('idle')
        sessionStorage.removeItem('playwright_ai_generating')
        // 尝试找回刚生成的脚本
        const genName = sessionStorage.getItem('playwright_ai_gen_name')
        if (genName) {
          try {
            const res = await playwrightApi.list(genName)
            if (res.success && res.scripts?.length > 0) {
              setGeneratedScript(res.scripts[0])
              localStorage.setItem('Playwright_ai_generatedScript', JSON.stringify(res.scripts[0]))
            }
          } catch {}
          sessionStorage.removeItem('playwright_ai_gen_name')
        }
      }, 500)
      return true
    }
    return false
  })
  const [genStage, setGenStage] = useState(savedState.genStage || 'idle')
  const [streamContent, setStreamContent] = useState('')
  const [generatedScript, setGeneratedScript] = useState(
    savedState.generating ? null : (savedState.generatedScript || null)
  )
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
  const [batchExecuting, setBatchExecuting] = useState(false)
  const [playwrightBatchStatus, setPlaywrightBatchStatus] = useState(null)
  const [pyunitBatchStatus, setPyunitBatchStatus] = useState(null)
  const socketRef = useRef(null)
  const abortControllerRef = useRef(null)
  const pollTimerRef = useRef(null)        // 用于清理单次测试轮询定时器
  const pollBatchTimerRef = useRef(null)   // 用于清理批量测试轮询定时器
  const pollMaxRef = useRef(0)              // 最大轮询次数（300次=10分钟，2秒间隔）

  const [PyunitRequirement, setPyunitRequirement] = useState(savedState.PyunitRequirement || '')
  const [PyunitScriptName, setPyunitScriptName] = useState(savedState.PyunitScriptName || '')
  const [PyunitTestName, setPyunitTestName] = useState('')
  const [pyunitSelectedKeys, setPyunitSelectedKeys] = useState([])
  const [PyunitGenerating, setPyunitGenerating] = useState(false)
  const [PyunitGenStage, setPyunitGenStage] = useState('idle')
  const [PyunitGenerated, setPyunitGenerated] = useState(savedState.PyunitGenerated || null)
  const [PyunitScripts, setPyunitScripts] = useState([])
  const [PyunitExecuting, setPyunitExecuting] = useState(savedState.PyunitExecuting || false)
  const [PyunitExecStatus, setPyunitExecStatus] = useState(savedState.PyunitExecStatus || null)
  const [PyunitImportVisible, setPyunitImportVisible] = useState(false)
  const [PyunitImportContent, setPyunitImportContent] = useState('')
  const [PyunitDeleting, setPyunitDeleting] = useState(null)

  const [PlaywrightPrompts, setPlaywrightPrompts] = useState([])
  const [PlaywrightPromptId, setPlaywrightPromptId] = useState(null)
  const [PlaywrightUseBuiltinPrompt, setPlaywrightUseBuiltinPrompt] = useState(true)
  const [PlaywrightPromptCategory, setPlaywrightPromptCategory] = useState('')
  const [PyunitPrompts, setPyunitPrompts] = useState([])
  const [PyunitPromptId, setPyunitPromptId] = useState(null)
  const [PyunitUseBuiltinPrompt, setPyunitUseBuiltinPrompt] = useState(true)
  const [PyunitPromptCategory, setPyunitPromptCategory] = useState('')
  const [categoryMap, setCategoryMap] = useState({})

  useEffect(() => {
    saveAllToStorage({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating, genStage, streamContent, PyunitRequirement, PyunitScriptName, PyunitGenerated, PyunitExecuting, PyunitExecStatus })
  }, [requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest, testStatus, executing, generating, genStage, PyunitRequirement, PyunitScriptName, PyunitGenerated, PyunitExecuting, PyunitExecStatus])

  const clearAllState = () => {
    clearAllStorage()
    setRequirement('')
    setScriptName('')
    setTestName('')
    setGeneratedScript(null)
    setSelectedScript(null)
    setSearchKeyword('')
    setExecuting(false)
    setCurrentTest(null)
    setTestStatus(null)
    setPyunitRequirement('')
    setPyunitScriptName('')
    setPyunitGenerating(false)
    setPyunitGenStage('idle')
    setPyunitGenerated(null)
    setPyunitExecuting(false)
    setPyunitExecStatus(null)
    setPyunitImportVisible(false)
    setPyunitImportContent('')
    message.success(t('playwright.testlab.pageStateCleared'))
  }

  const currentTestRef = useRef(currentTest)
  currentTestRef.current = currentTest

  useEffect(() => {
    fetchScripts(searchKeyword)

    socketRef.current = io('/test')

    socketRef.current.on('test_status_update', (data) => {
      const testId = currentTestRef.current?.test_id
      if (testId && data.test_id === testId) {
        setTestStatus(data)
        if (data.status === 'completed' || data.status === 'failed' || data.status === 'stopped') {
          setExecuting(false)
          if (data.status === 'completed') {
            message.success(t('playwright.testlab.testExecutionCompleted'))
          } else {
            message.error(t('playwright.testlab.testExecution') + (data.status === 'stopped' ? t('playwright.dashboard.statusStopped') : t('playwright.dashboard.statusFailed')) + '：' + data.message)
          }
        }
      }
    })

    // 恢复页面后检查是否有正在执行的测试
    const testId = currentTest?.test_id || testStatus?.test_id
    if (testId && executing) {
      console.log('[Restore] resuming test:', testId, 'executing:', executing)
      playwrightApi.result(testId).then(res => {
        if (res.success && res.status) {
          setTestStatus(res)
          if (res.status === 'completed' || res.status === 'failed' || res.status === 'stopped') {
            setExecuting(false)
          }
        }
      }).catch(() => {
        // 后端查不到（重启过），清除本地缓存状态
        setExecuting(false)
        setCurrentTest(null)
        setTestStatus(null)
        clearAllStorage()
      })
    } else if (executing && !testId) {
      setExecuting(false)
    }

    // 自动刷新脚本列表（每30秒）
    const refreshInterval = setInterval(() => {
      fetchScripts(searchKeywordRef.current)
    }, 30000)

    return () => {
      clearInterval(refreshInterval)
      if (socketRef.current) {
        socketRef.current.disconnect()
        socketRef.current = null
      }
    }
  }, [])

  const fetchScripts = async (keyword = '') => {
    try {
      const res = await playwrightApi.list(keyword)
      if (res.success) {
        setScripts(res.scripts || [])
      }
    } catch (error) {
      console.error('Failed to fetch scripts:', error)
    }
  }

  const searchTimerRef = useRef(null)
  const searchKeywordRef = useRef('')
  searchKeywordRef.current = searchKeyword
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
      const res = await playwrightApi.import(formData)
      if (res.success) {
        message.success(t('playwright.testlab.scriptImportSuccess', { name: res.name }))
        setImportModalVisible(false)
        setImportContent('')
        fetchScripts(searchKeyword)
      } else {
        message.error(t('playwright.testlab.importFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('playwright.testlab.importFailed', { error: error.message }))
    } finally {
      setImporting(false)
    }
    return false
  }

  const handleImportContent = async () => {
    if (!importContent.trim()) {
      message.warning(t('playwright.testlab.pleasePasteScriptContent'))
      return
    }
    setImporting(true)
    try {
      const res = await playwrightApi.import({ content: importContent })
      if (res.success) {
        message.success(t('playwright.testlab.scriptImportSuccess', { name: res.name }))
        setImportModalVisible(false)
        setImportContent('')
        fetchScripts(searchKeyword)
      } else {
        message.error(t('playwright.testlab.importFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('playwright.testlab.importFailed', { error: error.message }))
    } finally {
      setImporting(false)
    }
  }

  const handleDeleteScript = async (scriptId, name) => {
    setDeletingId(scriptId)
    try {
      const res = await playwrightApi.delete(scriptId)
      if (res.success) {
        message.success(t('playwright.testlab.scriptDeleted', { name }))
        if (selectedScript && selectedScript.name === name) {
          setSelectedScript(null)
        }
        fetchScripts(searchKeyword)
      } else {
        message.error(t('playwright.testlab.deleteFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('playwright.testlab.deleteFailed', { error: error.message }))
    } finally {
      setDeletingId(null)
    }
  }

  const handleDeleteSelected = async () => {
    const ids = selectedRowKeys
    if (ids.length === 0) {
      message.warning(t('playwright.testlab.pleaseSelectScriptsToDelete'))
      return
    }
    let successCount = 0
    let failCount = 0
    for (const id of ids) {
      try {
        const res = await playwrightApi.delete(id)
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
      message.success(t('playwright.testlab.deleteSuccess', { successCount, failCount }))
      setSelectedRowKeys([])
      fetchScripts(searchKeyword)
    } else {
      message.error(t('playwright.testlab.deleteFailedShort'))
    }
  }

  const handleExportScript = (scriptId) => {
    a.href = playwrightApi.export(scriptId)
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
        throw new Error(err.error || t('playwright.testlab.exportFailed'))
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
      message.success(t('playwright.testlab.exportSuccess', { count: ids.length }))
    } catch (error) {
      message.error(t('playwright.testlab.exportFailed', { error: error.message }))
    }
  }

  const handleImportSelectedToExec = () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('playwright.testlab.pleaseSelectScriptsFirst'))
      return
    }
    const firstSelected = scripts.find(s => (s.script_id || s.name) === selectedRowKeys[0])
    if (firstSelected) {
      setSelectedScript(firstSelected)
      setGeneratedScript(null)
      const cleanName = firstSelected.name.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx').replace('.jmx', '')
      setTestName(cleanName)
      message.success(t('playwright.testlab.scriptImportedToExec', { name: cleanName }))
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
      message.success(t('playwright.testlab.scriptImportedToExec', { name: cleanName }))
    }
    setTestNameImportVisible(false)
    setTestNameSelectedKeys([])
  }

  const handleParseFile = async (file) => {
    const MAX_SIZE = 3 * 1024 * 1024 // 3MB
    if (file.size > MAX_SIZE) {
      message.error(t('playwright.testlab.fileSizeExceeded'))
      return false
    }
    if (requirement.trim()) {
      return new Promise((resolve) => {
        Modal.confirm({
          title: t('playwright.testlab.requirementBoxHasContent'),
          content: t('playwright.testlab.importReplaceContent'),
          okText: t('playwright.testlab.replace'),
          cancelText: t('playwright.testlab.mergeAppend'),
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
    setGenerating(true)
    try {
      const res = await playwrightApi.parseFile(file)
      if (res.success) {
        setRequirement(prev => mergeMode ? (prev + '\n' + res.content) : res.content)
        message.success(t('playwright.testlab.parseSuccess', { name: file.name, mode: mergeMode ? t('playwright.testlab.mergeAppend') : t('playwright.testlab.replace') }), 4)
      } else {
        message.error(t('playwright.testlab.parseFailed', { error: res.error }))
      }
    } catch (error) {
      message.error(t('playwright.testlab.parseFailed', { error: error.message }))
    } finally {
      setGenerating(false)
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
        const header = t('playwright.testlab.reqTableHeader')
        const separator = '|-----|---------|---------|'
        finalRequirement = finalRequirement + '\n\n' + header + '\n' + separator + '\n' + tableText
      }
    }
    if (!finalRequirement.trim()) {
      message.warning(t('playwright.testlab.pleaseEnterTestRequirement'))
      return
    }

    setGenerating(true)
    setGenStage('thinking')
    setStreamContent('')
    sessionStorage.setItem('playwright_ai_generating', 'true')
    sessionStorage.setItem('playwright_ai_gen_name', scriptName || '')
    abortControllerRef.current = new AbortController()

    let _success = false
    try {
      setGenStage('parsing')
      const res = await playwrightApi.generate({
        requirement: finalRequirement,
        name: scriptName || undefined,
        ...(PlaywrightUseBuiltinPrompt && PlaywrightPromptId ? { prompt_template_id: PlaywrightPromptId } : {})
      }, { signal: abortControllerRef.current.signal })

      if (res.success) {
        _success = true
        setGenStage('saving')
        setGeneratedScript(res)
        localStorage.setItem('Playwright_ai_generatedScript', JSON.stringify(res))
        fetchScripts(searchKeyword)
        setGenStage('done')
        message.success(t('playwright.testlab.scriptGenerated'))
      } else {
        setGenStage('idle')
        message.error(t('playwright.testlab.generateFailed', { error: res.error }))
      }
    } catch (error) {
      if (error.name === 'CanceledError' || error.name === 'AbortError') {
        setGenStage('idle')
        message.info(t('playwright.testlab.generationStopped'))
      } else {
        setGenStage('idle')
        message.error(t('playwright.testlab.generateFailed', { error: error.message }))
      }
    } finally {
      setGenerating(false)
      try { sessionStorage.removeItem('playwright_ai_generating') } catch {}
      abortControllerRef.current = null
      if (!_success) {
        setGenStage('idle')
      }
    }
  }

  const handleStopGenerate = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
    }
    setGenerating(false)
    setGenStage('idle')
    try { sessionStorage.removeItem('playwright_ai_generating') } catch {}
    abortControllerRef.current = null
    message.info(t('playwright.testlab.generationStopped'))
  }

  const handleExecuteTest = async () => {
    if (!generatedScript && !selectedScript) {
      message.warning(t('playwright.testlab.pleaseGenerateOrSelectScript'))
      return
    }

    const scriptId = generatedScript?.script_id || selectedScript?.script_id
    if (!scriptId) {
      message.warning(t('playwright.testlab.invalidScriptId'))
      return
    }

    setExecuting(true)
    setTestStatus(null)
    try {
      const res = await playwrightApi.execute({
        script_id: scriptId,
        test_name: testName || `${t('playwright.testlab.test')}_${dayjs().format('MMDD_HHmmss')}`
      })

      if (res.success) {
        message.success(t('playwright.testlab.testStarted'))
        setCurrentTest({ test_id: res.execution_id })
        setTestStatus({
          test_id: res.execution_id,
          status: 'pending',
        progress: 0,
        message: t('playwright.testlab.preparingTest')
      })
      saveAllToStorage({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest: res, testStatus: { test_id: res.execution_id, status: 'pending', progress: 0, message: t('playwright.testlab.preparingTest') }, executing: true, generating, genStage, PyunitRequirement, PyunitScriptName, PyunitGenerated, PyunitExecuting, PyunitExecStatus })
      pollPlaywrightResult(res.execution_id)
      } else {
        message.error(t('playwright.testlab.startFailed', { error: res.error || '' }))
        setExecuting(false)
        saveAllToStorage({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest: null, testStatus: null, executing: false, generating, genStage, PyunitRequirement, PyunitScriptName, PyunitGenerated, PyunitExecuting, PyunitExecStatus })
      }
    } catch (error) {
      message.error(t('playwright.testlab.startFailed', { error: error.message }))
      setExecuting(false)
      saveAllToStorage({ requirement, scriptName, testName, generatedScript, selectedScript, searchKeyword, currentTest: null, testStatus: null, executing: false, generating, genStage, PyunitRequirement, PyunitScriptName, PyunitGenerated, PyunitExecuting, PyunitExecStatus })
    }
  }

  const handleStopTest = async () => {
    if (!currentTest) return
    try {
      const res = await playwrightApi.stop(currentTest.test_id)
      if (res.success) {
        message.info(t('playwright.testlab.stopCommandSent'))
      } else {
        // 后端查不到执行记录（重启过或已结束），清除本地状态
        setExecuting(false)
        setCurrentTest(null)
        setTestStatus(null)
        clearAllStorage()
      }
    } catch (error) {
      // 404 表示执行记录不存在，清除本地状态
      setExecuting(false)
      setCurrentTest(null)
      setTestStatus(null)
      clearAllStorage()
    }
  }

  const handleBatchExecute = async () => {
    if (selectedRowKeys.length === 0) {
      message.warning(t('playwright.testlab.pleaseSelectScriptsToExec'))
      return
    }
    if (playwrightBatchStatus?.status === 'running') {
      message.warning(t('playwright.testlab.batchAlreadyRunning'))
      return
    }
    setBatchExecuting(true)
    setPlaywrightBatchStatus({ total: selectedRowKeys.length, current: 0, status: 'running', results: [] })
    try {
      const res = await playwrightApi.batchExecute({ script_ids: selectedRowKeys })
      if (res.success) {
        message.success(t('playwright.testlab.batchExecStarted', { total: res.total }))
        if (pollBatchTimerRef.current) { clearTimeout(pollBatchTimerRef.current); pollBatchTimerRef.current = null }
        let batchPollCount = 0
        const MAX_BATCH_POLL = 600  // 3秒×600次 = 30分钟上限
        const pollBatch = async () => {
          batchPollCount++
          if (batchPollCount > MAX_BATCH_POLL) {
            setPlaywrightBatchStatus(prev => ({ ...prev, status: 'timeout' }))
            setBatchExecuting(false)
            pollBatchTimerRef.current = null
            return
          }
          try {
            const r = await playwrightApi.batchResult(res.batch_id)
            if (r.success) {
              setPlaywrightBatchStatus(r)
              if (r.status === 'running') {
                pollBatchTimerRef.current = setTimeout(pollBatch, 3000)
              } else {
                setBatchExecuting(false)
                pollBatchTimerRef.current = null
                message.success(`${t('playwright.testlab.batchCompletedDetail')}：${r.results.filter(x => x.status === 'completed').length}/${r.total} 成功`)
              }
            } else {
              setBatchExecuting(false)
              pollBatchTimerRef.current = null
            }
          } catch {
            setBatchExecuting(false)
            pollBatchTimerRef.current = null
          }
        }
        pollBatchTimerRef.current = setTimeout(pollBatch, 3000)
      } else {
        message.error(t('playwright.testlab.startFailed', { error: res.error || '' }))
        setBatchExecuting(false)
      }
    } catch (error) {
      message.error(t('playwright.testlab.startFailed', { error: error.message }))
      setBatchExecuting(false)
    }
  }

  const handlePlaywrightBatchStop = async () => {
    if (!playwrightBatchStatus?.batch_id) return
    try {
      await playwrightApi.batchStop(playwrightBatchStatus.batch_id)
      setPlaywrightBatchStatus({ ...playwrightBatchStatus, status: 'stopped' })
      message.success(t('playwright.testlab.batchStopped'))
    } catch (e) {
      message.error(t('playwright.testlab.stopFailed') + ': ' + e.message)
    }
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
      message.error(t('playwright.testlab.loadReportFailed'))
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
      stopped: 4
    }
    return statusMap[testStatus.status] || 0
  }

  const scriptColumns = [
    {
      title: t('playwright.testdata.scriptName'),
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
      render: (text) => (
        <Tooltip title={text}>
          <span style={{ cursor: 'pointer' }}>{text}</span>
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
      title: t('playwright.dashboard.time'),
      dataIndex: 'created_at',
      key: 'created_at',
      width: 140,
      render: (time) => time ? dayjs(time).format('MM-DD HH:mm') : '-'
    },
    {
      title: t('playwright.dashboard.userName'),
      dataIndex: 'created_by_name',
      key: 'created_by_name',
      width: 100,
      align: 'center',
      render: (name) => <span style={{ color: '#666' }}>{name || '-'}</span>
    }
  ]

  useEffect(() => {
    fetchPyunitScripts()
    // 加载分类映射
    promptApi.listCategories().then(r => {
      if (r.success) {
        const map = {}
        ;(r.categories || []).forEach(c => { map[c.code] = c })
        setCategoryMap(map)
      }
    }).catch(() => {})
    // 加载所有启用的 Prompt 模板（不传 category 加载全部）
    promptApi.list().then(r => {
      if (r.success) setPlaywrightPrompts(r.templates || [])
    }).catch(() => {})
    promptApi.list().then(r => { if (r.success) setPyunitPrompts(r.templates || []) }).catch(() => {})
    // 组件卸载时清理所有轮询定时器
    return () => {
      if (pollTimerRef.current) { clearTimeout(pollTimerRef.current); pollTimerRef.current = null }
      if (pollBatchTimerRef.current) { clearTimeout(pollBatchTimerRef.current); pollBatchTimerRef.current = null }
    }
  }, [])

  const handlePlaywrightCategoryChange = (category) => {
    setPlaywrightPromptCategory(category)
    setPlaywrightPromptId(null)
    promptApi.list(category || '').then(r => { if (r.success) setPlaywrightPrompts(r.templates || []) }).catch(() => {})
  }

  const handlePyunitCategoryChange = (category) => {
    setPyunitPromptCategory(category)
    setPyunitPromptId(null)
    promptApi.list(category || '').then(r => { if (r.success) setPyunitPrompts(r.templates || []) }).catch(() => {})
  }

  const fetchPyunitScripts = async (keyword = '') => {
    try {
      const res = await PyunitApi.list(keyword)
      if (res.success) {
        setPyunitScripts(res.scripts || [])
      }
    } catch (error) {
      console.error('Failed to fetch Pyunit scripts:', error)
    }
  }

  const handlePyunitGenerate = async () => {
    if (!PyunitRequirement.trim()) {
      message.warning(t('playwright.testlab.pleaseEnterTestRequirement'))
      return
    }

    setPyunitGenerating(true)
    setPyunitGenStage('thinking')
    setPyunitGenerated(null)

    try {
      setPyunitGenStage('thinking')
      const res = await PyunitApi.generate({
        requirement: PyunitRequirement,
        name: PyunitScriptName || `Pyunit_${Date.now()}`,
        ...(PyunitUseBuiltinPrompt && PyunitPromptId ? { prompt_template_id: PyunitPromptId } : {})
      })

      setPyunitGenStage('saving')
      if (res.success) {
        setPyunitGenerated(res)
        setPyunitGenStage('done')
        message.success(t('playwright.testlab.pyunitScriptGenerated'))
        fetchPyunitScripts()
      } else {
        setPyunitGenStage('idle')
        message.error(res.error || t('playwright.testlab.generateFailed'))
      }
    } catch (error) {
      setPyunitGenStage('idle')
      message.error(t('playwright.testlab.generateFailed', { error: error.message }))
    } finally {
      setPyunitGenerating(false)
    }
  }

  const handlePyunitExecute = async () => {
    if (!PyunitGenerated?.script_id) {
      message.warning(t('playwright.testlab.pleaseGenerateScriptFirst'))
      return
    }

    setPyunitExecuting(true)
    setPyunitExecStatus({ status: 'running', message: t('playwright.testlab.testStarting') })

    try {
      const res = await PyunitApi.execute({
        script_id: PyunitGenerated.script_id
      })

      if (res.success) {
        pollPyunitResult(res.execution_id)
      } else {
        setPyunitExecStatus({ status: 'failed', message: res.error })
        setPyunitExecuting(false)
      }
    } catch (error) {
      setPyunitExecStatus({ status: 'failed', message: error.message })
      setPyunitExecuting(false)
    }
  }

  const handlePyunitBatchExecute = async () => {
    if (pyunitSelectedKeys.length === 0) {
      message.warning(t('playwright.testlab.pleaseSelectScriptsToExec'))
      return
    }
    setBatchExecuting(true)
    setPyunitBatchStatus({ total: pyunitSelectedKeys.length, current: 0, status: 'running', results: [] })
    try {
      const res = await PyunitApi.batchExecute({ script_ids: pyunitSelectedKeys })
      if (res.success) {
        message.success(t('playwright.testlab.batchExecStarted', { total: res.total }))
        if (pollBatchTimerRef.current) { clearTimeout(pollBatchTimerRef.current); pollBatchTimerRef.current = null }
        let batchPollCount = 0
        const MAX_BATCH_POLL = 600  // 3秒×600次 = 30分钟上限
        const pollPyunitBatch = async () => {
          batchPollCount++
          if (batchPollCount > MAX_BATCH_POLL) {
            setPyunitBatchStatus(prev => ({ ...prev, status: 'timeout' }))
            setBatchExecuting(false)
            pollBatchTimerRef.current = null
            return
          }
          try {
            const r = await PyunitApi.batchResult(res.batch_id)
            if (r.success) {
              setPyunitBatchStatus(r)
              if (r.status === 'running') {
                pollBatchTimerRef.current = setTimeout(pollPyunitBatch, 3000)
              } else {
                setBatchExecuting(false)
                pollBatchTimerRef.current = null
                message.success(`${t('playwright.testlab.batchCompletedDetail')}：${r.results.filter(x => x.status === 'completed').length}/${r.total} 成功`)
              }
            } else {
              setBatchExecuting(false)
              pollBatchTimerRef.current = null
            }
          } catch {
            setBatchExecuting(false)
            pollBatchTimerRef.current = null
          }
        }
        pollBatchTimerRef.current = setTimeout(pollPyunitBatch, 3000)
      } else {
        message.error(t('playwright.testlab.startFailed', { error: res.error || '' }))
        setBatchExecuting(false)
      }
    } catch (error) {
      message.error(t('playwright.testlab.startFailed', { error: error.message }))
      setBatchExecuting(false)
    }
  }

  const pollPlaywrightResult = (executionId) => {
    // 清理上一次轮询
    if (pollTimerRef.current) { clearTimeout(pollTimerRef.current); pollTimerRef.current = null }
    pollMaxRef.current = 0
    const MAX_POLL = 300  // 2秒×300次 = 10分钟上限
    const poll = async () => {
      pollMaxRef.current++
      if (pollMaxRef.current > MAX_POLL) {
        setExecuting(false)
        setTestStatus({ status: 'timeout', message: t('playwright.testlab.testFailed') })
        return
      }
      try {
        const res = await playwrightApi.result(executionId)
        if (res.success) {
          const progress = res.status === 'completed' ? 100 : res.status === 'running' ? 50 : 0
          setTestStatus({
            status: res.status,
            progress: progress,
            message: res.status === 'completed' ? t('playwright.testlab.testCompleted') : res.status === 'failed' ? t('playwright.testlab.testFailed') : t('playwright.testlab.testing'),
            result: res
          })
          if (res.status === 'running' || res.status === 'pending') {
            pollTimerRef.current = setTimeout(poll, 2000)
          } else {
            setExecuting(false)
            pollTimerRef.current = null
          }
        }
      } catch (error) {
        setTestStatus({ status: 'failed', message: error.message })
        setExecuting(false)
        pollTimerRef.current = null
      }
    }
    poll()
  }

  const pollPyunitResult = (executionId) => {
    // 清理之前的轮询定时器
    if (pollTimerRef.current) { clearTimeout(pollTimerRef.current); pollTimerRef.current = null }
    pollMaxRef.current = 0
    const MAX_POLL = 300  // 2秒×300次 = 10分钟上限

    const poll = async () => {
      pollMaxRef.current++
      if (pollMaxRef.current > MAX_POLL) {
        setPyunitExecStatus({ status: 'failed', message: t('playwright.testlab.pollTimeout') })
        setPyunitExecuting(false)
        pollTimerRef.current = null
        return
      }
      try {
        const res = await PyunitApi.result(executionId)
        if (res.success) {
          setPyunitExecStatus({
            status: res.status,
            message: res.status === 'completed' ? t('playwright.testlab.testCompleted') : res.status === 'failed' ? t('playwright.testlab.testFailed') : t('playwright.testlab.testing'),
            result: res
          })

          if (res.status === 'running') {
            pollTimerRef.current = setTimeout(poll, 2000)
          } else {
            setPyunitExecuting(false)
            pollTimerRef.current = null
          }
        } else {
          setPyunitExecStatus({ status: 'failed', message: res.error || t('playwright.testlab.testFailed') })
          setPyunitExecuting(false)
          pollTimerRef.current = null
        }
      } catch (error) {
        setPyunitExecStatus({ status: 'failed', message: error.message })
        setPyunitExecuting(false)
        pollTimerRef.current = null
      }
    }
    poll()
  }

  const handlePyunitDelete = async (scanId) => {
    setPyunitDeleting(scanId)
    try {
      await PyunitApi.delete(scanId)
      message.success(t('playwright.testlab.scriptDeleted'))
      fetchPyunitScripts()
      if (PyunitGenerated?.script_id === scanId) {
        setPyunitGenerated(null)
      }
    } catch (error) {
      message.error(t('playwright.testlab.deleteFailed', { error: error.message }))
    } finally {
      setPyunitDeleting(null)
    }
  }

  const handlePyunitImport = () => {
    setPyunitImportVisible(true)
  }

  const handlePyunitImportOk = async () => {
    if (!PyunitImportContent.trim()) {
      message.warning(t('playwright.testlab.pleaseEnterScriptContent'))
      return
    }
    try {
      const res = await PyunitApi.import({ content: PyunitImportContent })
      if (res.success) {
        setPyunitGenerated({ content: res.content, name: res.name, script_id: res.script_id })
        setPyunitImportVisible(false)
        setPyunitImportContent('')
        message.success(t('playwright.testlab.scriptImportSuccess'))
      }
    } catch (error) {
      message.error(t('playwright.testlab.importFailed', { error: error.message }))
    }
  }

  return (
    <div className="fade-in">
      <Tabs defaultActiveKey="generate" size="large">
        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <RobotOutlined style={{ color: '#1890ff', marginRight: 6 }} />
              {t('playwright.testlab.playwrightScriptGen')}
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
                    <span style={{ fontWeight: 600 }}>{t('playwright.testlab.smartScriptGen')}</span>
                  </Space>
                }
                bordered={false}
                style={{ width: '100%', borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
              >
                <Space direction="vertical" style={{ width: '100%' }} size="middle">
                  {/* 脚本名称 */}
                  <div style={{ background: '#f6ffed', padding: '12px 16px', borderRadius: 8, border: '1px solid #b7eb8f' }}>
                    <Space size={4} style={{ marginBottom: 8 }}>
                      <Tag color="green" size="small">{t('playwright.testlab.step1')}</Tag>
                      <Text strong style={{ fontSize: 14 }}>{t('playwright.testlab.scriptNameOptional')}</Text>
                    </Space>
                    <Input
                      placeholder={t("playwright.testlab.enterScriptNameOrAuto")}
                      value={scriptName}
                      onChange={(e) => setScriptName(e.target.value)}
                      prefix={<FileTextOutlined style={{ color: '#52c41a' }} />}
                      style={{ borderRadius: 6 }}
                    />
                  </div>

                  {/* 需求描述 */}
                  <div style={{ background: '#e6f7ff', padding: '12px 16px', borderRadius: 8, border: '1px solid #91d5ff' }}>
                    <Space size={4} style={{ marginBottom: 8 }}>
                      <Tag color="blue" size="small">{t('playwright.testlab.step2')}</Tag>
                      <Text strong style={{ fontSize: 14 }}>{t('playwright.testlab.testRequirement')}</Text>
                    </Space>
                    <TextArea
                      rows={5}
                      placeholder={t("playwright.testlab.requirementPlaceholder")}
                      value={requirement}
                      onChange={(e) => setRequirement(e.target.value)}
                      style={{ borderRadius: 6, resize: 'none' }}
                    />
                    <Text type="secondary" style={{ fontSize: 12, marginTop: 6, display: 'block' }}>
                      {t("playwright.testlab.detailTip")}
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
                    {generating ? t('playwright.testlab.aiGeneratingScriptDots') : <>{'✨ '}{t('playwright.testlab.generatePlaywrightScript')}</>}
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
                      {t('playwright.testlab.stopGenerate')}
                    </Button>
                  )}

                  {/* {t('playwright.testlab.importRequirementFile')} */}
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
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
                        {t('playwright.testlab.importRequirementFile')}
                      </Button>
                    </Upload>
                    <Space size={4}>
                      <Switch checked={PlaywrightUseBuiltinPrompt} onChange={v => { setPlaywrightUseBuiltinPrompt(v); if (!v) setPlaywrightPromptId(null) }} size="small" />
                      <Text type="secondary" style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{t('playwright.testlab.builtinPrompt')}</Text>
                    </Space>
                    {PlaywrightUseBuiltinPrompt && (
                      <Space direction="vertical" size={4} style={{ width: '100%' }}>
                        <Select
                          allowClear
                          placeholder={t("playwright.testlab.selectCategoryPlaceholder")}
                          style={{ width: '100%', height: 36 }}
                          value={PlaywrightPromptCategory}
                          onChange={handlePlaywrightCategoryChange}
                          options={Object.entries(categoryMap).map(([k, v]) => ({ value: k, label: v.label || k }))}
                        />
                        <Select
                          allowClear
                          showSearch
                          placeholder={t("playwright.testlab.promptSelect")}
                          style={{ width: '100%', height: 36 }}
                          value={PlaywrightPromptId}
                          onChange={setPlaywrightPromptId}
                          filterOption={(input, option) => (option?.label || '').toLowerCase().includes(input.toLowerCase())}
                          options={PlaywrightPrompts.map(p => ({ value: p.id, label: p.name }))}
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
                    <span style={{ fontWeight: 600 }}>{t('playwright.testlab.genResult')}</span>
                  </Space>
                }
                bordered={false}
                style={{ width: '100%', borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
              >
                {generating ? (
                  <div style={{ padding: '24px 0' }}>
                    <Steps current={['thinking','parsing','saving'].indexOf(genStage)} size="small">
                      <Step title={t('playwright.testlab.stepAiAnalysis')} description={t('playwright.testlab.stepAnalyzingDesc')} />
                      <Step title={t('playwright.testlab.stepParseResponse')} description={t('playwright.testlab.stepParsingDesc')} />
                      <Step title={t('playwright.testlab.stepSaveScript')} description={t('playwright.testlab.stepSavingDesc')} />
                    </Steps>
                    <Text type="secondary" style={{ display: 'block', textAlign: 'center', marginTop: 12 }}>
                      {genStage === 'thinking' && <Spin size="small" />}
                      {genStage === 'thinking' ? ' ' + t('playwright.testlab.aiAnalyzing') : ''}
                      {genStage === 'parsing' ? ' ' + t('playwright.testlab.parsingAi') : ''}
                      {genStage === 'saving' ? ' ' + t('playwright.testlab.savingScript') : ''}
                    </Text>
                    {streamContent && (
                      <Card
                        size="small"
                        style={{ marginTop: 12, maxHeight: 300, overflowY: 'auto', background: '#1e1e1e', borderRadius: 8 }}
                      >
                        <pre style={{ color: '#d4d4d4', fontSize: 12, whiteSpace: 'pre-wrap', wordBreak: 'break-all', margin: 0, padding: 8 }}>
                          {streamContent}
                        </pre>
                      </Card>
                    )}
                  </div>
                ) : generatedScript ? (
                  <div>
                    <Alert
                      message={t("playwright.testlab.scriptGenSuccess")}
                      description={
                        <div>
                          <p><strong>{t('playwright.testlab.scriptNameLabel')}</strong> {generatedScript.name}</p>
                          <p><strong>{t('playwright.testlab.scriptPathLabel')}</strong> {generatedScript.path}</p>
                        </div>
                      }
                      type="success"
                      showIcon
                      style={{ marginBottom: 16 }}
                    />
                    <div style={{ marginTop: 16 }}>
                      <Text strong style={{ fontSize: 14, display: 'block', marginBottom: 8 }}>{t('playwright.testlab.recentRecords')}</Text>
                      <Table
                        dataSource={scripts.slice(0, 5)}
                        columns={[
                          {
                            title: t('playwright.testlab.fileName'),
                            dataIndex: 'name',
                            key: 'name',
                            ellipsis: true,
                            render: (text) => (
                              <Tooltip title={text}>
                                <span style={{ fontWeight: 500 }}>{text.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx')}</span>
                              </Tooltip>
                            )
                          },
                          {
                            title: t('playwright.testlab.createTime'),
                            dataIndex: 'created_at',
                            key: 'created_at',
                            width: 140,
                            align: 'center',
                            render: (t) => <span style={{ color: '#666' }}>{t ? dayjs(t).format('MM-DD HH:mm') : '-'}</span>
                          },
                          {
                            title: t('playwright.dashboard.userName'),
                            dataIndex: 'created_by_name',
                            key: 'created_by_name',
                            width: 90,
                            align: 'center',
                            render: (user) => <span style={{ color: '#666' }}>{user || '-'}</span>
                          }
                        ]}
                        rowKey={(record) => record.script_id || record.name}
                        size="small"
                        pagination={false}
                        bordered
                        locale={{ emptyText: t('playwright.testlab.noGenResult') }}
                      />
                    </div>
                  </div>
                ) : (
                  <Empty description={t('playwright.testlab.noGenResultHint')} />
                )}
              </Card>
            </Col>
          </Row>
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <RocketOutlined style={{ color: '#fa8c16', marginRight: 6 }} />
              {t('playwright.testlab.playwrightBatchGen')}
            </span>
          }
          key="batch-history"
        >
          <PlaywrightBatchPanel />
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <ThunderboltOutlined style={{ color: '#faad14', marginRight: 6 }} />
              {t('playwright.testlab.playwrightTestExec')}
            </span>
          }
          key="execute"
        >
          <Row gutter={[16, 16]}>
            {/* ===== 左侧：{t('playwright.testlab.execConfig')} + {t('playwright.testlab.scriptLib')} ===== */}
            <Col xs={24} lg={8}>
              {/* {t('playwright.testlab.execConfig')} */}
              <Card
                title={
                  <Space>
                    <RocketOutlined style={{ color: '#1890ff', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('playwright.testlab.execConfig')}</span>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)', marginBottom: 16 }}
                bodyStyle={{ padding: '16px 20px' }}
              >
                <Space direction="vertical" style={{ width: '100%' }} size="middle">
                  {/* {t('playwright.testlab.currentScript')} */}
                  <div>
                    <Text strong style={{ fontSize: 14 }}>{t('playwright.testlab.currentScript')}</Text>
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
                            {generatedScript.name.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx')}
                          </Tag>
                          <Text type="secondary" style={{ fontSize: 12 }}>{t('playwright.testlab.aiGenerated')}</Text>
                        </>
                      ) : selectedScript ? (
                        <>
                          <FileSearchOutlined style={{ color: '#52c41a', fontSize: 16 }} />
                          <Tag color="green" style={{ fontSize: 13, fontWeight: 500 }}>
                            {selectedScript.name.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx')}
                          </Tag>
                          <Text type="secondary" style={{ fontSize: 12 }}>{t('playwright.testlab.scriptLib')}导入</Text>
                        </>
                      ) : (
                        <>
                          <InfoCircleOutlined style={{ color: '#bfbfbf', fontSize: 16 }} />
                          <Text type="secondary" style={{ fontSize: 13 }}>未选择脚本 — 请在下方{t('playwright.testlab.scriptLib')}中勾选并导入</Text>
                        </>
                      )}
                    </div>
                  </div>

                  {/* {t('playwright.testlab.testName')} */}
                  <div>
                    <Space style={{ width: '100%', justifyContent: 'space-between' }} align="center">
                      <Text strong style={{ fontSize: 14 }}>{t('playwright.testlab.testName')}</Text>
                      <Button
                        type="link"
                        size="small"
                        icon={<SwapOutlined />}
                        onClick={() => setTestNameImportVisible(true)}
                        disabled={scripts.length === 0}
                        style={{ padding: 0, fontSize: 13 }}
                      >
                        从{t('playwright.testlab.scriptLib')}导入
                      </Button>
                    </Space>
                    <Input
                      placeholder={t('playwright.testlab.taskNamePlaceholder')}
                      value={testName}
                      onChange={(e) => setTestName(e.target.value)}
                      style={{ marginTop: 8, borderRadius: 6, height: 36 }}
                      suffix={
                        <Tooltip title={t('playwright.testlab.selectScriptNameFromLib')}>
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
                      {executing ? t('playwright.dashboard.statusRunning') : t('playwright.testlab.startTest')}
                    </Button>
                    {executing && (
                      <Button
                        danger
                        icon={<StopOutlined />}
                        onClick={handleStopTest}
                        size="large"
                        style={{ borderRadius: 8, height: 44, fontSize: 14 }}
                      >
                        {t('playwright.testlab.stop')}
                      </Button>
                    )}
                  </Space>
                </Space>
              </Card>

              {/* Playwright{t('playwright.testlab.scriptLib')} */}
              <Card
                title={
                  <Space>
                    <CodeOutlined style={{ color: '#722ed1', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>Playwright{t('playwright.testlab.scriptLib')}</span>
                    <Tag color="purple" style={{ fontSize: 12 }}>{scripts.length}</Tag>
                  </Space>
                }
                bordered={false}
                style={{ borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
                bodyStyle={{ padding: '12px 16px 4px' }}
                extra={
                  <Tooltip title={t('playwright.testlab.refresh')}>
                    <Button shape="circle" icon={<ReloadOutlined />} size="small" onClick={() => fetchScripts(searchKeyword)} />
                  </Tooltip>
                }
              >
                <Input
                  prefix={<SearchOutlined style={{ color: '#bfbfbf' }} />}
                  placeholder={t("playwright.testlab.searchScriptName")}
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
                      <span>{t('playwright.testlab.selectedCount')} <Text strong style={{ color: '#1890ff', fontSize: 14 }}>{selectedRowKeys.length}</Text> {t('playwright.testlab.scriptsUnit')}</span>
                    </Space>
                    <Space size={8}>
                      <Button
                        size="small"
                        type="primary"
                        icon={<ImportOutlined />}
                        onClick={handleImportSelectedToExec}
                        style={{ borderRadius: 6 }}
                      >
                        导入到{t('playwright.testlab.execConfig')}
                      </Button>
                      <Button
                        size="small"
                        type="primary"
                        icon={<PlayCircleOutlined />}
                        loading={batchExecuting}
                        onClick={handleBatchExecute}
                        style={{ borderRadius: 6, background: '#52c41a', borderColor: '#52c41a' }}
                      >
                        {t('playwright.testlab.batchExecute')}
                      </Button>
                      <Button
                        size="small"
                        onClick={() => setSelectedRowKeys([])}
                        style={{ borderRadius: 6 }}
                      >
                        {t('playwright.testlab.cancelSelection')}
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
                        text: t('playwright.prompt.selectAll'),
                        onSelect: (allKeys) => setSelectedRowKeys(allKeys)
                      }
                    ]
                  }}
                  pagination={{
                    pageSize: 5,
                    size: 'small',
                    showSizeChanger: false,
                    showTotal: (total) => t('playwright.dashboard.totalItems', { total })
                  }}
                  scroll={{ y: 240 }}
                  locale={{ emptyText: <Empty description={t("playwright.testlab.noScripts")} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
                  style={{ borderRadius: 8 }}
                />
              </Card>
            </Col>

            {/* ===== 右侧：{t('playwright.testlab.execStatusMonitor')} ===== */}
            <Col xs={24} lg={16}>
              <Card
                title={
                  <Space>
                    <BarChartOutlined style={{ color: '#52c41a', fontSize: 18 }} />
                    <span style={{ fontWeight: 600 }}>{t('playwright.testlab.execStatusMonitor')}</span>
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
                        <Step title={t('playwright.testlab.stepPrepare')} description={t('playwright.testlab.stepValidateScript')} />
                        <Step title={t('playwright.testlab.stepExecute')} description={t('playwright.testlab.stepRunTest')} />
                        <Step title={t('playwright.testlab.stepAnalyze')} description={t('playwright.testlab.stepExtractMetrics')} />
                        <Step title={t('playwright.testlab.stepReport')} description={t('playwright.testlab.stepGenerateReport')} />
                        <Step title={t('playwright.testlab.stepCompleted')} description={t('playwright.testlab.stepTestEnd')} />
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
                        {testStatus.progress}% {t('playwright.dashboard.done')}
                      </Text>
                    </div>

                    {/* 状态提示 */}
                    <Alert
                      message={
                        <Space size={8}>
                          {statusConfig[testStatus.status]?.icon}
                          <Text strong style={{ fontSize: 15 }}>{statusConfig[testStatus.status]?.text}</Text>
                        </Space>
                      }
                      description={
                        <Text style={{ fontSize: 13 }}>{testStatus.message}</Text>
                      }
                      type={testStatus.status === 'failed' ? 'error' : testStatus.status === 'completed' ? 'success' : 'info'}
                      showIcon={false}
                      style={{ borderRadius: 8 }}
                    />

                    {/* Playwright {t('playwright.testlab.testResult')} */}
                    {testStatus.result && (
                      <Space direction="vertical" style={{ width: '100%' }} size="middle">
                        <Divider style={{ margin: '8px 0', fontWeight: 600, fontSize: 15 }}>
                          <Space><CheckCircleOutlined style={{ color: '#52c41a' }} />{t('playwright.testlab.testResult')}</Space>
                        </Divider>
                        <Row gutter={16}>
                          <Col span={8}>
                            <Card size="small"><Statistic title={t("playwright.testlab.stepPassed")} value={testStatus.result.passed || 0} valueStyle={{ color: '#52c41a' }} suffix={`/ ${(testStatus.result.passed||0)+(testStatus.result.failed||0)}`} /></Card>
                          </Col>
                          <Col span={8}>
                            <Card size="small"><Statistic title={t("playwright.testlab.stepFailed")} value={testStatus.result.failed || 0} valueStyle={{ color: '#f5222d' }} /></Card>
                          </Col>
                          <Col span={8}>
                            <Card size="small"><Statistic title={t("playwright.testlab.stepDuration")} value={testStatus.result.elapsed || 0} suffix={t("playwright.testlab.seconds")} /></Card>
                          </Col>
                        </Row>
                        {testStatus.result.stdout && (
                          <>
                            <Text strong style={{ fontSize: 13 }}>{t('playwright.testlab.outputLog')}</Text>
                            <pre style={{ background: '#1e1e1e', color: '#d4d4d4', padding: 12, borderRadius: 6, maxHeight: 200, overflow: 'auto', fontSize: 12, lineHeight: 1.5 }}>{testStatus.result.stdout}</pre>
                          </>
                        )}
                        {testStatus.result.stderr && (
                          <>
                            <Text strong style={{ fontSize: 13, color: '#f5222d' }}>{t('playwright.testlab.errorOutput')}</Text>
                            <pre style={{ background: '#fff2f0', color: '#cf1322', padding: 12, borderRadius: 6, maxHeight: 150, overflow: 'auto', fontSize: 12, lineHeight: 1.5 }}>{testStatus.result.stderr}</pre>
                          </>
                        )}
                        {testStatus.result.summary && (
                          <>
                            <Text strong style={{ fontSize: 13 }}>{t('playwright.testlab.summary')}</Text>
                            <pre style={{ background: '#f6ffed', padding: 12, borderRadius: 6, maxHeight: 200, overflow: 'auto', fontSize: 12, lineHeight: 1.5 }}>{testStatus.result.summary}</pre>
                          </>
                        )}
                      </Space>
                    )}
                  </Space>
                ) : playwrightBatchStatus ? (
                  <Space direction="vertical" style={{ width: '100%' }} size="large">
                    <div style={{ background: '#fafafa', padding: '16px 20px', borderRadius: 10 }}>
                      <Steps current={playwrightBatchStatus.current} size="small" status={playwrightBatchStatus.status === 'running' ? 'process' : 'finish'}>
                        {playwrightBatchStatus.scripts?.slice(0, 5).map((_, i) => (
                          <Step key={i} title={`${i+1}`} description={playwrightBatchStatus.results[i]?.status === 'completed' ? t('playwright.testlab.batchCompleted') : playwrightBatchStatus.results[i]?.status === 'error' ? t('playwright.testlab.batchFailed') : playwrightBatchStatus.results[i]?.status === 'timeout' ? t('playwright.testlab.batchTimeout') : i === playwrightBatchStatus.current ? t('playwright.testlab.batchExecuting') : t('playwright.testlab.batchWaiting')} />
                        ))}
                        {playwrightBatchStatus.total > 5 && <Step title="..." description={t('playwright.testlab.remaining', { count: playwrightBatchStatus.total - 5 })} />}
                      </Steps>
                    </div>
                    <div style={{ textAlign: 'center', padding: '8px 0' }}>
                      <Progress type="dashboard" percent={Math.round(playwrightBatchStatus.current / playwrightBatchStatus.total * 100)} status="active" strokeColor={{ '0%': '#1890ff', '100%': '#52c41a' }} strokeWidth={10} width={180} />
                      <Text type="secondary" style={{ display: 'block', marginTop: 8, fontSize: 13 }}>
                        {playwrightBatchStatus.current} / {playwrightBatchStatus.total} {t('playwright.dashboard.done')}
                      </Text>
                    </div>
                    <Alert message={<Space><PlayCircleOutlined /><Text strong>{t('playwright.testlab.playwrightBatchRunning')}</Text></Space>} description={<Text>正在执行第 {playwrightBatchStatus.current + 1} {t('playwright.testlab.scriptsUnit')}...</Text>} type="info" style={{ borderRadius: 8 }} />
                    <Popconfirm
                      title={t('playwright.testlab.confirmStopBatch')}
                      onConfirm={handlePlaywrightBatchStop}
                      okText={t("playwright.testlab.confirm")}
                      cancelText={t('playwright.testlab.cancel')}
                    >
                      <Button danger icon={<StopOutlined />} size="small" style={{ marginTop: 8 }}>{t('playwright.testlab.stop')}</Button>
                    </Popconfirm>
                  </Space>
                ) : (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={
                      <Space direction="vertical" size="small">
                        <Text type="secondary" style={{ fontSize: 14 }}>{t('playwright.testlab.noExecutingTest')}</Text>
                        <Text type="secondary" style={{ fontSize: 13 }}>{t("playwright.testlab.configureScriptHint")}</Text>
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
                      {t('playwright.testlab.goGenerateScript')}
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
              {t('playwright.testlab.pyunitScriptGen')}
            </span>
          }
          key="Pyunit-generate"
        >
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <Card title={'🤖 ' + t('playwright.testlab.cardPyunitGen')} bordered={false}>
                <Space direction="vertical" style={{ width: '100%' }} size="large">
                  <div>
                    <Text strong>{t('playwright.testlab.scriptNameOptional')}</Text>
                    <Input
                      placeholder={t("playwright.testlab.enterScriptName")}
                      value={PyunitScriptName}
                      onChange={(e) => setPyunitScriptName(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <div>
                    <Text strong>{t('playwright.testlab.testRequirement')}</Text>
                    <TextArea
                      rows={5}
                      placeholder={t("playwright.testlab.requirementPlaceholder")}
                      value={PyunitRequirement}
                      onChange={(e) => setPyunitRequirement(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                  <Button
                    type="primary"
                    icon={<RobotOutlined />}
                    onClick={handlePyunitGenerate}
                    loading={PyunitGenerating}
                    block
                    size="large"
                  >
                    {PyunitGenerating ? t('playwright.testlab.aiGeneratingDots') : t('playwright.testlab.aiGeneratedPytest')}
                  </Button>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                    <Upload
                      accept=".py"
                      showUploadList={false}
                      beforeUpload={(file) => {
                        const reader = new FileReader()
                        reader.onload = (e) => {
                          setPyunitRequirement(e.target.result)
                          message.success(t('playwright.chatpanel.fileImported', { name: file.name }))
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
                       {t('playwright.testlab.importRequirementFile')}
                      </Button>
                    </Upload>
                    <Space size={4}>
                      <Switch checked={PyunitUseBuiltinPrompt} onChange={v => { setPyunitUseBuiltinPrompt(v); if (!v) setPyunitPromptId(null) }} size="small" />
                      <Text type="secondary" style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{t('playwright.testlab.builtinPrompt')}</Text>
                    </Space>
                    {PyunitUseBuiltinPrompt && (
                      <Space direction="vertical" size={4} style={{ width: '100%' }}>
                        <Select
                          allowClear
                          placeholder={t("playwright.testlab.selectCategoryPlaceholder")}
                          style={{ width: '100%', height: 36 }}
                          value={PyunitPromptCategory}
                          onChange={handlePyunitCategoryChange}
                          options={Object.entries(categoryMap).map(([k, v]) => ({ value: k, label: v.label || k }))}
                        />
                        <Select
                          allowClear
                          showSearch
                          placeholder={t("playwright.testlab.promptSelect")}
                          style={{ width: '100%', height: 36 }}
                          value={PyunitPromptId}
                          onChange={setPyunitPromptId}
                          filterOption={(input, option) => (option?.label || '').toLowerCase().includes(input.toLowerCase())}
                          options={PyunitPrompts.map(p => ({ value: p.id, label: p.name }))}
                        />
                      </Space>
                    )}
                  </div>
                </Space>
              </Card>
            </Col>

            <Col xs={24} lg={12}>
              <Card title={'📋 ' + t('playwright.testlab.cardGenResult')} bordered={false}>
                {PyunitGenerating ? (
                  <div style={{ padding: '24px 0', textAlign: 'center' }}>
                    <Steps current={['thinking', 'saving'].indexOf(PyunitGenStage)} size="small">
                      <Step title={t('playwright.testlab.stepAiAnalysis')} description={t('playwright.testlab.generatingPytest')} />
                      <Step title={t('playwright.testlab.stepSaveScript')} description={t('playwright.testlab.stepSavingDesc')} />
                    </Steps>
                    <Text type="secondary" style={{ display: 'block', marginTop: 12 }}>
                      {PyunitGenStage === 'thinking' ? ' ' + t('playwright.testlab.aiAnalyzing') : ' ' + t('playwright.testlab.savingScript')}
                    </Text>
                  </div>
                ) : PyunitGenerated ? (
                  <Space direction="vertical" style={{ width: '100%' }} size="middle">
                    <Alert
                      message={t("playwright.testlab.scriptGenSuccess")}
                      type="success"
                      showIcon
                      style={{ marginBottom: 8 }}
                    />
                    <div style={{ background: '#f6ffed', padding: 12, borderRadius: 4, maxHeight: 200, overflow: 'auto' }}>
                      <pre style={{ margin: 0, fontSize: 11, fontFamily: 'monospace' }}>
                        {PyunitGenerated.content?.substring(0, 600)}...
                      </pre>
                    </div>
                    <Button
                      type="primary"
                      icon={<ArrowRightOutlined />}
                      onClick={() => document.querySelector('[data-node-key="Pyunit-execute"]')?.click()}
                      block
                    >
                      {t('playwright.testlab.goExecute')}
                    </Button>
                    <Button
                      icon={<UploadOutlined />}
                      onClick={handlePyunitImport}
                      block
                    >
                      {t('playwright.testlab.importScript')}
                    </Button>
                  </Space>
                ) : (
                  <Empty description={t('playwright.testlab.noGenResult')} />
                )}
              </Card>
            </Col>
          </Row>
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <RocketOutlined style={{ color: '#1890ff', marginRight: 6 }} />
              {t('playwright.testlab.pytestBatchGen')}
            </span>
          }
          key="pytest-batch"
        >
          <PytestBatchPanel />
        </TabPane>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <PlayCircleOutlined style={{ color: '#fa541c', marginRight: 6 }} />
              {t('playwright.testlab.pyunitTestExec')}
            </span>
          }
          key="Pyunit-execute"
        >
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={8}>
              <Card title={'⚡ ' + t('playwright.testlab.cardExecConfig')} bordered={false}>
                <Space direction="vertical" style={{ width: '100%' }} size="middle">
                  <div>
                    <Text strong>{t('playwright.testlab.currentScript')}</Text>
                    <div style={{ marginTop: 8, padding: '6px 12px', background: '#f5f5f5', borderRadius: 4 }}>
                      {PyunitGenerated ? (
                        <Space>
                          <Tag color="blue">{PyunitGenerated.name}</Tag>
                          <Text type="secondary" style={{ fontSize: 12 }}>已{t('playwright.testlab.select')}</Text>
                        </Space>
                      ) : (
                        <Text type="secondary">{t("playwright.testlab.notSelected")}</Text>
                      )}
                    </div>
                  </div>

                  <div>
                    <Text strong>{t('playwright.testlab.testName')}</Text>
                    <Input
                      placeholder={t('playwright.testlab.enterTestNameOrAuto')}
                      value={PyunitTestName}
                      onChange={(e) => setPyunitTestName(e.target.value)}
                      style={{ marginTop: 8 }}
                    />
                  </div>

                  <Space style={{ width: '100%' }}>
                    <Button
                      type="primary"
                      icon={<PlayCircleOutlined />}
                      onClick={handlePyunitExecute}
                      loading={PyunitExecuting}
                      disabled={!PyunitGenerated}
                      block
                    >
                      {PyunitExecuting ? t('playwright.testlab.testing') : t('playwright.testlab.runTest')}
                    </Button>
                  </Space>
                </Space>
              </Card>

              <Card
                title={<Space><CodeOutlined /><span>{t('playwright.testlab.pyunitScriptLib')}</span><Tag color="blue">{PyunitScripts.length}</Tag></Space>}
                bordered={false}
                style={{ marginTop: 16, borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.06)' }}
                extra={<Button icon={<ReloadOutlined />} size="small" onClick={() => fetchPyunitScripts()} />}
              >
                {pyunitSelectedKeys.length > 0 && (
                  <div style={{ marginBottom: 10, padding: '8px 12px', background: 'linear-gradient(90deg, #e6f7ff, #f0f5ff)', border: '1px solid #91d5ff', borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <Space>
                      <CheckCircleOutlined style={{ color: '#1890ff' }} />
                      <span>{t('playwright.testlab.selectedCount')} <Text strong style={{ color: '#1890ff' }}>{pyunitSelectedKeys.length}</Text> {t('playwright.testlab.scriptsUnit')}</span>
                    </Space>
                    <Space size={8}>
                      <Button size="small" type="primary" icon={<ImportOutlined />} onClick={() => {
                        const selected = PyunitScripts.filter(s => pyunitSelectedKeys.includes(s.script_id))
                        if (selected.length > 0) {
                          setPyunitGenerated(selected[0])
                          setPyunitScriptName(selected[0].name)
                          setPyunitTestName(selected[0].name)
                          message.success(t('playwright.testlab.scriptsImported', { count: selected.length }))
                        }
                        setPyunitSelectedKeys([])
                      }}>
                        导入到{t('playwright.testlab.execConfig')}
                      </Button>
                      <Button size="small" type="primary" icon={<PlayCircleOutlined />} loading={batchExecuting} onClick={handlePyunitBatchExecute} style={{ borderRadius: 6, background: '#52c41a', borderColor: '#52c41a' }}>
                        {t('playwright.testlab.batchExecute')}
                      </Button>
                      <Button size="small" onClick={() => setPyunitSelectedKeys([])}>{t('playwright.testlab.cancelSelection')}</Button>
                    </Space>
                  </div>
                )}
                <Table
                  dataSource={PyunitScripts}
                  columns={[
                    { title: t('playwright.prompt.name'), dataIndex: 'name', key: 'name' },
                    { title: t('playwright.testlab.createTime'), dataIndex: 'created_at', key: 'created_at', width: 140, render: t => t ? dayjs(t).format('MM-DD HH:mm') : '-' },
                    {
                      title: t('playwright.testlab.action'), key: 'action', width: 80,
                      render: (_, record) => (
                        <Button size="small" type="primary" ghost onClick={() => { setPyunitGenerated(record); setPyunitScriptName(record.name) }}>
                          {t('playwright.testlab.select')}
                        </Button>
                      )
                    }
                  ]}
                  rowKey="script_id"
                  size="small"
                  rowSelection={{
                    selectedRowKeys: pyunitSelectedKeys,
                    onChange: (keys) => setPyunitSelectedKeys(keys),
                  }}
                  pagination={{ pageSize: 5, showTotal: (total) => t('playwright.dashboard.totalItems', { total }) }}
                  locale={{ emptyText: <Empty description={t("playwright.testlab.noScripts")} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
                />
                {pyunitBatchStatus && (
                  <PytestBatchPanel
                    batchStatus={pyunitBatchStatus}
                    onStop={async () => {
                      try {
                        const running = await PyunitApi.batchResult(pyunitBatchStatus.batch_id)
                        if (running.batch_id) {
                          await PyunitApi.batchStop(running.batch_id)
                          message.success(t('playwright.testlab.batchStopped'))
                        }
                      } catch {}
                      setPyunitBatchStatus(null)
                      setBatchExecuting(false)
                    }}
                  />
                )}
              </Card>
            </Col>

            <Col xs={24} lg={16}>
              <Card title={'📊 ' + t('playwright.testlab.cardTestResult')} bordered={false}>
                {PyunitExecStatus ? (
                  <div>
                    {PyunitExecStatus.status === 'running' && (
                      <div style={{ textAlign: 'center', padding: 24 }}>
                        <Spin size="large" />
                        <p style={{ marginTop: 16 }}>{PyunitExecStatus.message}</p>
                      </div>
                    )}
                    <Alert
                      message={PyunitExecStatus.status === 'completed' ? t('playwright.testlab.testCompleted') : PyunitExecStatus.status === 'failed' ? t('playwright.testlab.testFailed') : t('playwright.testlab.testing')}
                      type={PyunitExecStatus.status === 'completed' ? 'success' : PyunitExecStatus.status === 'failed' ? 'error' : 'info'}
                    />
                    {PyunitExecStatus.result && (
                      <Space direction="vertical" style={{ width: '100%', marginTop: 16 }} size="middle">
                        <Row gutter={16}>
                          <Col span={6}>
                            <Card size="small"><Statistic title={t("playwright.testlab.stepPassed")} value={PyunitExecStatus.result.passed || 0} valueStyle={{ color: '#52c41a' }} /></Card>
                          </Col>
                          <Col span={6}>
                            <Card size="small"><Statistic title={t("playwright.testlab.stepFailed")} value={PyunitExecStatus.result.failed || 0} valueStyle={{ color: '#f5222d' }} /></Card>
                          </Col>
                          <Col span={6}>
                            <Card size="small"><Statistic title={t("playwright.testlab.stepError")} value={PyunitExecStatus.result.errors || 0} valueStyle={{ color: '#faad14' }} /></Card>
                          </Col>
                          <Col span={6}>
                            <Card size="small"><Statistic title={t("playwright.testlab.stepDuration")} value={PyunitExecStatus.result.elapsed || 0} suffix={t("playwright.testlab.seconds")} /></Card>
                          </Col>
                        </Row>
                        {PyunitExecStatus.result.stdout && (
                          <>
                            <Text strong style={{ fontSize: 13 }}>{t('playwright.testlab.outputLog')}</Text>
                            <pre style={{ background: '#1e1e1e', color: '#d4d4d4', padding: 12, borderRadius: 6, maxHeight: 200, overflow: 'auto', fontSize: 12, lineHeight: 1.5 }}>{PyunitExecStatus.result.stdout}</pre>
                          </>
                        )}
                        {PyunitExecStatus.result.stderr && (
                          <>
                            <Text strong style={{ fontSize: 13, color: '#f5222d' }}>{t('playwright.testlab.errorOutput')}</Text>
                            <pre style={{ background: '#fff2f0', color: '#cf1322', padding: 12, borderRadius: 6, maxHeight: 150, overflow: 'auto', fontSize: 12, lineHeight: 1.5 }}>{PyunitExecStatus.result.stderr}</pre>
                          </>
                        )}
                        {PyunitExecStatus.result.summary && (
                          <pre style={{ background: '#f6ffed', padding: 12, borderRadius: 6, maxHeight: 200, overflow: 'auto', fontSize: 12, lineHeight: 1.5 }}>{PyunitExecStatus.result.summary}</pre>
                        )}
                      </Space>
                    )}
                  </div>
                ) : (
                  <Empty description={t('playwright.testlab.noTestResult')}>
                    <Button type="primary" onClick={() => document.querySelector('[data-node-key="Pyunit-generate"]')?.click()}>
                      {t('playwright.testlab.goGenerateScript')}
                    </Button>
                  </Empty>
                )}
              </Card>
            </Col>
          </Row>
        </TabPane>

        <Modal
          title={t("playwright.testlab.importPyunitCode")}
          open={PyunitImportVisible}
          onOk={handlePyunitImportOk}
          onCancel={() => { setPyunitImportVisible(false); setPyunitImportContent('') }}
          okText={t("playwright.testlab.confirmImport")}
        >
          <TextArea
            rows={10}
            placeholder={t("playwright.testlab.pastePyunitCodeHint")}
            value={PyunitImportContent}
            onChange={(e) => setPyunitImportContent(e.target.value)}
            style={{ fontFamily: 'monospace' }}
          />
        </Modal>

        <TabPane
          tab={
            <span style={{ fontSize: 15, fontWeight: 600 }}>
              <MessageOutlined style={{ color: '#722ed1', marginRight: 6 }} />
              {t('playwright.testlab.aiChat')}
            </span>
          }
          key="chat"
        >
          <ChatPanel serviceType="playwright" />
        </TabPane>
      </Tabs>

      <Modal
        title={
          <Space>
            <SwapOutlined />
            <span>从{t('playwright.testlab.scriptLib')}导入{t('playwright.testlab.testName')}</span>
          </Space>
        }
        open={testNameImportVisible}
        onCancel={() => { setTestNameImportVisible(false); setTestNameSelectedKeys([]) }}
        width={600}
        footer={[
          <Button key="cancel" onClick={() => { setTestNameImportVisible(false); setTestNameSelectedKeys([]) }}>
            {t('playwright.testlab.cancel')}
          </Button>,
          <Button
            key="import"
            type="primary"
            icon={<ImportOutlined />}
            disabled={testNameSelectedKeys.length === 0}
            onClick={() => handlePickTestNameFromLibrary(testNameSelectedKeys[0])}
          >
            导入到{t('playwright.testlab.execConfig')}
          </Button>
        ]}
      >
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <Text type="secondary">选择一{t('playwright.testlab.scriptsUnit')}，点击「导入到{t('playwright.testlab.execConfig')}」将脚本名称填入「{t('playwright.testlab.testName')}」输入框</Text>
          <Table
            dataSource={scripts}
            columns={[
              {
                title: t('playwright.testdata.scriptName'),
                dataIndex: 'name',
                key: 'name',
                ellipsis: true,
                render: (text) => text.replace(/_[a-f0-9-]{36}\.jmx$/, '.jmx').replace('.jmx', '')
              },
              {
                title: t('playwright.testlab.modifyTime'),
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
            locale={{ emptyText: <Empty description={t("playwright.testlab.noScripts")} image={Empty.PRESENTED_IMAGE_SIMPLE} /> }}
          />
        </Space>
      </Modal>

      <Modal
        title={t("playwright.testlab.cardScriptContent")}
        open={scriptModalVisible}
        onCancel={() => setScriptModalVisible(false)}
        width={900}
        footer={[
          <Button key="close" onClick={() => setScriptModalVisible(false)}>
            {t('playwright.testlab.close')}
          </Button>
        ]}
      >
        {selectedScript && (
          <div style={{ background: '#f5f5f5', padding: 16, borderRadius: 4, maxHeight: 600, overflow: 'auto' }}>
            <pre style={{ margin: 0, fontSize: 12 }}>
              {selectedScript.content || t('common.loading')}
            </pre>
          </div>
        )}
      </Modal>

      <Modal
        title={
          <Space>
            <UploadOutlined />
            <span>{t('playwright.testlab.importPlaywrightScript')}</span>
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
          <Card size="small" title={t("playwright.testlab.methodUploadFile")} style={{ background: '#fafafa' }}>
            <Upload
              accept=".jmx"
              showUploadList={false}
              beforeUpload={handleImportFile}
            >
              <Button icon={<UploadOutlined />} loading={importing} block>
                {importing ? t('playwright.testlab.importing') : t('playwright.testlab.selectJmxFile')}
              </Button>
            </Upload>
            <div style={{ marginTop: 8, fontSize: 12, color: '#999' }}>
              {t("playwright.testlab.jmxSupportHint")}
            </div>
          </Card>

          <Divider style={{ margin: '12px 0' }}>{t('playwright.testlab.or')}</Divider>

          <Card size="small" title={t("playwright.testlab.methodPasteContent")} style={{ background: '#fafafa' }}>
            <TextArea
              rows={10}
              placeholder={t("playwright.testlab.pasteScriptContentHint")}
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
              {importing ? t('playwright.testlab.importing') : t('playwright.testlab.confirmImport')}
            </Button>
          </Card>
        </Space>
      </Modal>

      <Modal
        title={t("playwright.testlab.cardReportPreview")}
        open={reportModalVisible}
        onCancel={() => setReportModalVisible(false)}
        width="90%"
        style={{ top: 20 }}
        footer={[
          <Button key="close" onClick={() => setReportModalVisible(false)}>
            {t('playwright.testlab.close')}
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

export default TestLab
