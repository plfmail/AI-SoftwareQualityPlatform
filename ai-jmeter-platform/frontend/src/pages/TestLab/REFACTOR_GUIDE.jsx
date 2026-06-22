/**
 * TestLab 组件拆分方案 — 从单体 3500 行 → 模块化组件树
 *
 * 当前问题:
 * - 1 个文件 40+ useState
 * - JMeter 和 Nmap 两套业务逻辑混在一起
 * - DOM querySelector 切换 Tab
 *
 * 拆分后结构:
 * frontend/src/pages/TestLab/
 *   index.jsx           — 路由入口，Tab 切换（受控模式）
 *   JmeterPanel.jsx     — JMeter Tab 容器（状态提升到这里）
 *   NmapPanel.jsx       — Nmap Tab 容器
 *   ChatPanel.jsx       — AI 对话 Tab
 *   components/
 *     JmeterGenerate.jsx    — JMeter 脚本生成表单
 *     JmeterExecute.jsx     — JMeter 执行面板（状态轮询 + WebSocket）
 *     JmeterBatch.jsx       — JMeter 批量执行
 *     NmapScan.jsx          — Nmap 扫描执行
 *     NmapScriptLib.jsx     — Nmap 脚本库
 *     NmapGenerate.jsx      — Nmap 脚本生成
 *     ExecuteStatus.jsx     — 通用执行状态面板
 *     AISuggestPanel.jsx    — AI 建议面板
 *     ReportDownload.jsx    — 报告下载
 *   hooks/
 *     useWebSocket.js       — WebSocket 连接（已修复）
 *     useExecutePoll.js     — 定时轮询（fallback，替代 useTestStatus）
 *   context/
 *     TestLabContext.jsx    — 共享状态 Context
 */

// ═══════════════════════════════════════════════════════════
// 1. TestLabContext.jsx — 共享状态
// ═══════════════════════════════════════════════════════════
import { createContext, useContext, useReducer } from 'react'

const TestLabContext = createContext(null)

const initialState = {
  activeTab: 'generate',          // 受控 Tab 替代 querySelector
  // JMeter
  jmeterScripts: [],
  generatedScript: null,
  executing: false,
  testStatus: null,
  testId: null,
  // Nmap
  nmapScripts: [],
  nmapScanning: false,
  nmapStatus: null,
  nmapScanId: null,
}

function testLabReducer(state, action) {
  switch (action.type) {
    case 'SET_TAB':
      return { ...state, activeTab: action.payload }
    case 'SET_JMETER_SCRIPTS':
      return { ...state, jmeterScripts: action.payload }
    case 'SET_GENERATED_SCRIPT':
      return { ...state, generatedScript: action.payload }
    case 'SET_EXECUTING':
      return { ...state, executing: action.payload }
    case 'SET_TEST_STATUS':
      return { ...state, testStatus: action.payload, testId: action.payload?.test_id }
    case 'SET_NMAP_SCRIPTS':
      return { ...state, nmapScripts: action.payload }
    case 'SET_NMAP_STATUS':
      return { ...state, nmapStatus: action.payload, nmapScanId: action.payload?.scan_id }
    default:
      return state
  }
}

export function TestLabProvider({ children }) {
  const [state, dispatch] = useReducer(testLabReducer, initialState)
  return (
    <TestLabContext.Provider value={{ state, dispatch }}>
      {children}
    </TestLabContext.Provider>
  )
}

export function useTestLab() {
  return useContext(TestLabContext)
}


// ═══════════════════════════════════════════════════════════
// 2. index.jsx — 受控 Tab 切换（替代 querySelector）
// ═══════════════════════════════════════════════════════════
import { Tabs } from 'antd'
import { useTestLab } from './context/TestLabContext'
import JmeterPanel from './JmeterPanel'
import NmapPanel from './NmapPanel'
import ChatPanel from './ChatPanel'

export default function TestLabPage() {
  const { state, dispatch } = useTestLab()

  const tabItems = [
    { key: 'generate', label: 'JMeter 生成', children: <JmeterPanel /> },
    { key: 'execute', label: 'JMeter 执行', children: <JmeterPanel /> },
    { key: 'nmap', label: 'Nmap 扫描', children: <NmapPanel /> },
    { key: 'chat', label: 'AI 对话', children: <ChatPanel /> },
  ]

  return (
    <Tabs
      activeKey={state.activeTab}
      onChange={(key) => dispatch({ type: 'SET_TAB', payload: key })}
      items={tabItems}
      destroyInactiveTabPane  // 卸载不可见 Tab，释放内存
    />
  )
}


// ═══════════════════════════════════════════════════════════
// 3. JmeterPanel.jsx — JMeter Tab 容器
// ═══════════════════════════════════════════════════════════
import { Tabs } from 'antd'
import JmeterGenerate from './components/JmeterGenerate'
import JmeterExecute from './components/JmeterExecute'
import JmeterBatch from './components/JmeterBatch'

export default function JmeterPanel() {
  const jmeterTabs = [
    { key: 'generate', label: '脚本生成', children: <JmeterGenerate /> },
    { key: 'run', label: '执行测试', children: <JmeterExecute /> },
    { key: 'batch', label: '批量执行', children: <JmeterBatch /> },
  ]
  return <Tabs items={jmeterTabs} destroyInactiveTabPane />
}


// ═══════════════════════════════════════════════════════════
// 4. JmeterExecute.jsx — 执行面板（WebSocket 主用 + 轮询兜底）
// ═══════════════════════════════════════════════════════════
import { useWebSocket } from '../hooks/useWebSocket'
import { useTestLab } from '../context/TestLabContext'
import { executeApi } from '../../services/api'

export default function JmeterExecute() {
  const { state, dispatch } = useTestLab()
  const { testId } = state

  // WebSocket 实时推送（主通道）
  const { connected: wsConnected, reconnecting } = useWebSocket(
    testId,
    (data) => {
      dispatch({ type: 'SET_TEST_STATUS', payload: data })
    }
  )

  // 轮询兜底：仅在 WebSocket 断开时启用
  useEffect(() => {
    if (wsConnected || !testId) return
    const interval = setInterval(async () => {
      try {
        const res = await executeApi.status(testId)
        if (res.success) {
          dispatch({ type: 'SET_TEST_STATUS', payload: res.data })
          // 终态停止轮询
          if (['completed', 'failed', 'stopped', 'stalled'].includes(res.data.status)) {
            clearInterval(interval)
          }
        }
      } catch { /* ignore */ }
    }, 5000)
    return () => clearInterval(interval)
  }, [testId, wsConnected])

  return (
    <div>
      {!wsConnected && testId && (
        <div style={{ color: 'orange' }}>
          {reconnecting ? '正在重连...' : 'WebSocket 未连接，使用轮询模式'}
        </div>
      )}
      <ExecuteStatusPanel />
    </div>
  )
}
