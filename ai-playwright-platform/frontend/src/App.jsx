import React, { useState, useEffect } from 'react'
import { Layout, Menu, Badge, Button, Dropdown, Avatar, Space, ConfigProvider } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import enUS from 'antd/locale/en_US'
import { useTranslation } from 'react-i18next'
import {
  DashboardOutlined, ExperimentOutlined, FileTextOutlined,
  SettingOutlined, BugOutlined, DatabaseOutlined, FormOutlined,
  UserOutlined, LogoutOutlined, DownOutlined, TeamOutlined,
  PlayCircleOutlined, ThunderboltOutlined
} from '@ant-design/icons'
import Dashboard from './pages/Dashboard'
import TestLab from './pages/TestLab'
import TestData from './pages/TestData'
import Reports from './pages/Reports'
import ScriptAnalyzer from './pages/ScriptAnalyzer'
import Settings from './pages/Settings'
import PromptManager from './pages/PromptManager'
import UserManage from './pages/UserManage'
import PromptLog from './pages/PromptLog'
import PlaywrightBatchPanel from './components/PlaywrightBatchPanel'
import PytestBatchPanel from './components/PytestBatchPanel'

const { Header, Sider, Content } = Layout

// 固定菜单配置（code → 组件映射）
const PAGE_COMPONENTS = {
  dashboard: Dashboard,
  testlab: TestLab,
  testdata: TestData,
  reports: Reports,
  analyzer: ScriptAnalyzer,
  settings: Settings,
  prompt: PromptManager,
  usermanage: UserManage,
  promptlog: PromptLog,
  playwright_batch: PlaywrightBatchPanel,
  pytest_batch: PytestBatchPanel,
}

// 图标映射
const ICON_MAP = {
  dashboard: <DashboardOutlined />,
  testlab: <ExperimentOutlined />,
  testdata: <DatabaseOutlined />,
  reports: <FileTextOutlined />,
  analyzer: <BugOutlined />,
  settings: <SettingOutlined />,
  prompt: <FormOutlined />,
  usermanage: <TeamOutlined />,
  promptlog: <FileTextOutlined />,
  playwright_batch: <PlayCircleOutlined />,
  pytest_batch: <ThunderboltOutlined />,
}

// 默认菜单（使用 i18n key，label 在 buildMenuItems 中通过 t() 翻译）
function getDefaultMenus() {
  return [
    { path: '/dashboard', i18nKey: 'menu.dashboard' },
    { path: '/script', i18nKey: 'menu.aiTestCreateLine1' },
    { path: '/test', i18nKey: 'menu.aiTestCreateLine1' },
    { path: '/data', i18nKey: 'menu.testDataMgmt' },
    { path: '/report', i18nKey: 'menu.testReportMgmt' },
    { path: '/Pyunit', i18nKey: 'menu.aiTestCreateLine1' },
    { path: '/settings', i18nKey: 'menu.systemConfig' },
    { path: '/prompt', i18nKey: 'menu.promptTemplate' },
    { path: '/prompt-log', i18nKey: 'menu.promptLog' },
    { path: '/admin/users', i18nKey: 'menu.userMgmt' },
  ]
}

function App() {
  const { t, i18n } = useTranslation()
  const [isLoggedIn, setIsLoggedIn] = useState(false)
  const [currentPage, setCurrentPage] = useState('dashboard')
  const [collapsed, setCollapsed] = useState(false)
  const [user, setUser] = useState(null)
  const [menus, setMenus] = useState([])
  const [loading, setLoading] = useState(true)
  const [isGenerating, setIsGenerating] = useState(false)
  const [antdLocale, setAntdLocale] = useState(zhCN)

  // 语言切换
  const toggleLanguage = () => {
    const newLang = i18n.language === 'zh' ? 'en' : 'zh'
    i18n.changeLanguage(newLang)
    setAntdLocale(newLang === 'zh' ? zhCN : enUS)
    localStorage.setItem('i18nextLng', newLang)
  }

  // 监控生成状态（检测 sessionStorage 变化）
  useEffect(() => {
    try {
      const gen = sessionStorage.getItem('playwright_ai_generating')
      setIsGenerating(gen === 'true')
    } catch {}

    const checkGenerating = () => {
      try {
        const gen = sessionStorage.getItem('playwright_ai_generating')
        setIsGenerating(gen === 'true')
      } catch {}
    }
    const interval = setInterval(checkGenerating, 800)
    return () => clearInterval(interval)
  }, [])

  // 初始化：从 URL 参数（Portal 跳转）或 localStorage 读取 token
  useEffect(() => {
    // 优先从 URL 参数读取（Portal 跳转时携带）
    const params = new URLSearchParams(window.location.search)
    const urlToken = params.get('token')
    const urlUser = params.get('user')

    if (urlToken) {
      // Portal 跳转：token 在 URL 中
      localStorage.setItem('token', urlToken)
      if (urlUser) {
        localStorage.setItem('user', JSON.stringify({ username: decodeURIComponent(urlUser) }))
      }
      // 清除 URL 参数（防止刷新时重复使用）
      const cleanUrl = window.location.origin + window.location.pathname
      window.history.replaceState({}, '', cleanUrl)
    }

    const token = localStorage.getItem('token')
    const userStr = localStorage.getItem('user')

    if (!token) {
      // 无 token：重定向到 Portal 登录
      window.location.href = 'http://127.0.0.1:3003'
      return
    }

    // 有 token：恢复用户状态（信任 Portal 认证，不验证 token）
    if (userStr) {
      try {
        const userData = JSON.parse(userStr)
        setUser(userData)
        setMenus(getDefaultMenus())
        setIsLoggedIn(true)
      } catch {
        handleLogout()
      }
    } else {
      setIsLoggedIn(true)
    }
    setLoading(false)
  }, [])

  const handleLogout = () => {
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    localStorage.removeItem('menus')
    localStorage.removeItem('permissions')
    setUser(null)
    setMenus([])
    setIsLoggedIn(false)
    setCurrentPage('dashboard')
    // 退出后跳转到 Portal 登录页
    window.location.href = 'http://127.0.0.1:3003'
  }

  // 菜单路径到页面 key 的映射
  const menuMap = {
    '/dashboard': 'dashboard',
    '/script': 'testlab',
    '/test': 'testlab',
    '/data': 'testdata',
    '/report': 'reports',
    '/Pyunit': 'testlab',
    '/settings': 'settings',
    '/prompt': 'prompt',
    '/prompt-log': 'promptlog',
    '/admin/users': 'usermanage',
  }

  // 构建菜单项
  const buildMenuItems = () => {
    const items = []
    const seen = new Set()
    ;(menus || []).forEach(m => {
      const key = menuMap[m.path]
      if (key && !seen.has(key)) {
        seen.add(key)
        let label
        if (m.i18nKey === 'menu.aiTestCreateLine1') {
          label = (
            <span style={{ whiteSpace: 'normal', lineHeight: '1.3' }}>
              {t('menu.aiTestCreateLine1')}<br />{t('menu.aiTestCreateLine2')}
            </span>
          )
        } else {
          label = t(m.i18nKey)
        }
        items.push({
          key,
          icon: ICON_MAP[key] || <DashboardOutlined />,
          label
        })
      }
    })
    return items
  }

  const menuItems = buildMenuItems()

  const renderPage = () => {
    const Component = PAGE_COMPONENTS[currentPage]
    if (!Component) return <Dashboard />
    return <Component />
  }

  // 当前页面标题
  const currentMenu = (menus || []).find(m => menuMap[m.path] === currentPage)
  const currentLabel = currentMenu
    ? (currentMenu.i18nKey === 'menu.aiTestCreateLine1'
      ? `${t('menu.aiTestCreateLine1')}${t('menu.aiTestCreateLine2')}`
      : t(currentMenu.i18nKey))
    : t('menu.dashboard')

  // 用户下拉菜单
  const userMenuItems = [
    {
      key: 'logout',
      icon: <LogoutOutlined />,
      label: t('common.logout'),
      onClick: handleLogout
    }
  ]

  if (loading) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div>{t('common.loading')}</div>
      </div>
    )
  }

  if (!isLoggedIn) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div>{t('common.redirecting')}</div>
      </div>
    )
  }

  return (
    <ConfigProvider locale={antdLocale} theme={{ token: { colorPrimary: '#1890ff' } }}>
      <Layout style={{ minHeight: '100vh' }}>
        <Sider
          trigger={null}
          collapsible
          collapsed={collapsed}
          theme="light"
          style={{
            boxShadow: '2px 0 8px rgba(0,0,0,0.06)',
            zIndex: 10
          }}
        >
          <div style={{
            height: 64,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            borderBottom: '1px solid #f0f0f0',
            fontSize: collapsed ? 14 : 18,
            fontWeight: 'bold',
            color: '#1890ff',
            padding: '0 16px',
            whiteSpace: 'nowrap',
            overflow: 'hidden'
          }}>
            {collapsed ? t('common.platformTitleShort') : t('common.platformTitle')}
          </div>
          <style>{`
            .app-sidebar-menu .ant-menu-item {
              height: auto !important;
              min-height: 52px !important;
              line-height: 20px !important;
              font-size: 15px !important;
              font-weight: 500;
              margin-bottom: 12px !important;
              border-radius: 8px !important;
              padding-top: 8px !important;
              padding-bottom: 8px !important;
              white-space: normal !important;
            }
            .app-sidebar-menu .ant-menu-item-icon {
              font-size: 18px !important;
              margin-right: 12px !important;
            }
            .app-sidebar-menu .ant-menu-item-selected {
              font-weight: 600;
            }
            .app-sidebar-menu .ant-menu-submenu-title {
              height: 52px !important;
              line-height: 52px !important;
              font-size: 15px !important;
              font-weight: 500;
              margin-bottom: 12px !important;
              border-radius: 8px !important;
            }
          `}</style>
          <Menu
            mode="inline"
            selectedKeys={[currentPage]}
            items={menuItems}
            onClick={({ key }) => setCurrentPage(key)}
            className="app-sidebar-menu"
            style={{ borderRight: 0, padding: '16px 12px' }}
          />
        </Sider>
        <Layout>
          <Header style={{
            padding: '0 24px',
            background: '#fff',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            boxShadow: '0 1px 4px rgba(0,0,0,0.06)',
            zIndex: 9
          }}>
            <div style={{ fontSize: 16, fontWeight: 500 }}>
              {currentLabel}
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
              <Badge status="success" text={t('common.normal')} />
              <Button size="small" onClick={toggleLanguage} style={{ fontWeight: 600 }}>
                {t('common.langToggle')}
              </Button>
              {user && (
                <Dropdown menu={{ items: userMenuItems }} placement="bottomRight">
                  <Button type="text" style={{ padding: '0 8px' }}>
                    <Space>
                      <Avatar size="small" icon={<UserOutlined />} style={{ background: '#1890ff' }} />
                      <span style={{ color: '#262626' }}>{user.username}</span>
                      <DownOutlined style={{ fontSize: 12, color: '#999' }} />
                    </Space>
                  </Button>
                </Dropdown>
              )}
              <span style={{ color: '#8c8c8c', fontSize: 12 }}>v1.0.0</span>
            </div>
          </Header>
          {isGenerating && (
            <div style={{
              background: 'linear-gradient(90deg, #1890ff, #722ed1)',
              color: '#fff',
              padding: '8px 24px',
              fontSize: 14,
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              position: 'sticky',
              top: 0,
              zIndex: 100
            }}>
              <span style={{
                display: 'inline-block',
                width: 8,
                height: 8,
                borderRadius: '50%',
                background: '#52c41a',
                animation: 'pulse 1.5s infinite'
              }} />
              {t('common.generating')}
            </div>
          )}
          <Content style={{
            margin: 24,
            padding: 24,
            background: '#fff',
            borderRadius: 8,
            minHeight: 280,
            overflow: 'auto'
          }}>
            {renderPage()}
          </Content>
        </Layout>
      </Layout>
    </ConfigProvider>
  )
}

export default App
