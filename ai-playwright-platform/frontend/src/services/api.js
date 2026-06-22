import axios from 'axios'

const API_BASE = '/api'

const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器：自动附加 token
api.interceptors.request.use(
  config => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    console.log(`[API Request] ${config.method?.toUpperCase()} ${config.url}`)
    return config
  },
  error => Promise.reject(error)
)

// 响应拦截器：401/403 时跳转登录
api.interceptors.response.use(
  response => response.data,
  error => {
    console.error('[API Error]', error)
    const status = error.response?.status
    if (status === 401 || status === 403) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      localStorage.removeItem('menus')
      localStorage.removeItem('permissions')
      // 避免在登录页本身时重复跳转
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    const errData = error.response?.data
    if (errData) {
      const enhancedError = new Error(errData.error || errData.message || error.message)
      enhancedError.response = error.response
      enhancedError.code = errData.code || status
      return Promise.reject(enhancedError)
    }
    return Promise.reject(error)
  }
)

// 脚本相关 API
export const scriptApi = {
  generate: (data, config) => api.post('/script/generate', data, config),
  generateStream: (data, signal) => {
    const token = localStorage.getItem('token')
    return fetch(`${API_BASE}/script/generate/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      },
      body: JSON.stringify(data),
      signal
    })
  },
  list: (keyword) => api.get(`/script/list${keyword ? '?keyword=' + encodeURIComponent(keyword) : ''}`),
  get: (id) => api.get(`/script/${id}`),
  delete: (id) => api.delete(`/script/${id}`),
  import: (data) => {
    // 支持文件上传或内容粘贴
    if (data instanceof FormData) {
      return api.post('/script/import', data, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
    }
    return api.post('/script/import', data)
  },
  export: (id) => `${API_BASE}/script/export/${id}`,
  exportBatch: (ids) => api.post('/script/export/batch', { script_ids: ids || [] }),
  exportAllUrl: () => `${API_BASE}/script/export/batch`,
  parseFile: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/script/parse-file', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000
    })
  }
}

// 执行相关 API
export const executeApi = {
  start: (data) => api.post('/execute/start', data),
  status: (id) => api.get(`/execute/status/${id}`),
  list: () => api.get('/execute/list'),
  stop: (id) => api.post(`/execute/stop/${id}`)
}

// 报告相关 API
export const reportApi = {
  list: () => api.get('/report/list'),
  download: (id) => `${API_BASE}/report/download/${id}`,
  view: (id) => api.get(`/report/view/${id}`),
  downloadCsv: (id) => `${API_BASE}/report/download/csv/${id}`,
  delete: (id) => api.delete(`/report/delete/${id}`)
}

// 数据相关 API
export const dataApi = {
  generate: (data) => api.post('/data/generate', data),
  list: () => api.get('/data/list'),
  preview: (id) => api.get(`/data/preview/${id}`),
  upload: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/data/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
  delete: (filename) => api.delete(`/data/delete/${encodeURIComponent(filename)}`)
}

// 分析相关 API
export const analyzeApi = {
  script: (data) => api.post('/analyze/script', data),
  security: (data) => api.post('/analyze/security', data),
  code: (data) => api.post('/analyze/code', data)
}

// 配置相关 API（新增）
export const configApi = {
  testOpenAI: (data) => api.post('/config/test/openai', data),
  testPlaywright: (data) => api.post('/config/test/playwright', data),
  savePlaywright: (data) => api.post('/config/save/playwright', data),
  testPyunit: (data) => api.post('/config/test/pyunit', data),
  savePyunit: (data) => api.post('/config/save/pyunit', data),
  export: () => api.get('/config/export'),
  import: (data) => api.post('/config/import', data),
  // 数据库配置
  testDatabase: (data) => api.post('/config/db/test', data),
  saveDatabase: (data) => api.post('/config/db/save', data),
  getDatabaseConfig: () => api.get('/config/db/config'),
  listDatabases: (data) => api.post('/config/db/databases', data)
}

// Pytest 单元测试相关 API
export const PyunitApi = {
  generate: (data) => api.post('/pytest/generate', data),
  list: (keyword) => api.get(`/pytest/list${keyword ? '?keyword=' + encodeURIComponent(keyword) : ''}`),
  delete: (id) => api.delete(`/pytest/${id}`),
  get: (id) => api.get(`/pytest/${id}`),
  import: (data) => {
    if (data instanceof FormData) {
      return api.post('/pytest/import', data, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
    }
    return api.post('/pytest/import', data)
  },
   execute: (data) => api.post('/pytest/execute', data),
  result: (executionId) => api.get(`/pytest/result/${executionId}`),
  status: (executionId) => api.get(`/pytest/status/${executionId}`),
  batchExecute: (data) => api.post('/pytest/batch-execute', data),
  batchGenerate: (data) => api.post('/pytest/batch-generate', data),
  batchList: () => api.get('/pytest/batch-list'),
  batchResult: (batchId) => api.get(`/pytest/batch-result/${batchId}`),
  batchStop: (batchId) => api.post(`/pytest/batch-stop/${batchId}`)
}

// Playwright UI 测试相关 API
export const playwrightApi = {
  generate: (data, config) => api.post('/playwright/generate', data, config),
  list: (keyword) => api.get(`/playwright/list${keyword ? '?keyword=' + encodeURIComponent(keyword) : ''}`),
  get: (id) => api.get(`/playwright/${id}`),
  delete: (id) => api.delete(`/playwright/${id}`),
  import: (data) => {
    if (data instanceof FormData) {
      return api.post('/playwright/import', data, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
    }
    return api.post('/playwright/import', data)
  },
  execute: (data) => api.post('/playwright/execute', data),
  status: (executionId) => api.get(`/playwright/status/${executionId}`),
  stop: (executionId) => api.post(`/playwright/stop/${executionId}`),
  result: (executionId) => api.get(`/playwright/result/${executionId}`),
  report: (executionId) => api.get(`/playwright/report/${executionId}`),
   parseFile: (file) => { const formData = new FormData(); formData.append('file', file); return api.post('/playwright/parse-file', formData, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 60000 }); },
  batchExecute: (data) => api.post('/playwright/batch-execute', data),
  batchResult: (batchId) => api.get(`/playwright/batch-result/${batchId}`),
  batchGenerate: (data) => api.post('/playwright/batch-generate', data),
  batchList: () => api.get('/playwright/batch-list'),
  batchStop: (batchId) => api.post(`/playwright/batch-stop/${batchId}`)
}

// Dashboard 统计相关 API
export const dashboardApi = {
  stats: () => api.get('/dashboard/stats')
}

export const promptApi = {
  list: (category) => api.get(`/prompt/list${category ? '?category=' + encodeURIComponent(category) : ''}`),
  get: (id) => api.get(`/prompt/${id}`),
  create: (data) => api.post('/prompt', data),
  update: (id, data) => api.put(`/prompt/${id}`, data),
  delete: (id) => api.delete(`/prompt/${id}`),
  generate: (data) => api.post('/prompt/generate', data),
  export: () => api.get('/prompt/export'),
  import: (data) => api.post('/prompt/import', data),
  // 分类管理
  listCategories: () => api.get('/prompt/categories'),
  createCategory: (data) => api.post('/prompt/categories', data),
  updateCategory: (code, data) => api.put(`/prompt/categories/${code}`, data),
  deleteCategory: (code) => api.delete(`/prompt/categories/${code}`)
}

// 认证相关 API
export const authApi = {
  login: (data) => api.post('/auth/login', data),
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me')
}

// 用户管理相关 API
export const userApi = {
  list: (params) => api.get('/user/list', { params }),
  get: (id) => api.get(`/user/${id}`),
  create: (data) => api.post('/user', data),
  update: (id, data) => api.put(`/user/${id}`, data),
  delete: (id) => api.delete(`/user/${id}`),
  resetPassword: (id, data) => api.put(`/user/${id}/password`, data),
  changeRole: (id, data) => api.put(`/user/${id}/role`, data),
  toggleStatus: (id, data) => api.put(`/user/${id}/status`, data),
  roles: () => api.get('/user/roles'),
  permissions: () => api.get('/user/permissions'),
  rolePermissions: (roleId) => api.get(`/user/roles/${roleId}/permissions`)
}

// AI 对话相关 API
export const chatApi = {
  listConversations: (serviceType = 'playwright') => api.get(`/chat/conversations?service_type=${serviceType}`),
  createConversation: (data) => api.post('/chat/conversations', data),
  deleteConversation: (id) => api.delete(`/chat/conversations/${id}`),
  getMessages: (id) => api.get(`/chat/conversations/${id}/messages`),
  sendMessage: (id, data) => api.post(`/chat/conversations/${id}/messages`, data),
  sendMessageStream: (id, data) => {
    const token = localStorage.getItem('token')
    return fetch(`${API_BASE}/chat/conversations/${id}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      },
      body: JSON.stringify({ ...data, stream: true })
    })
  },
  streamChat: (messages) => {
    const token = localStorage.getItem('token')
    return fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      },
      body: JSON.stringify({ messages })
    })
  }
}

export const logApi = {
  list: (params) => api.get('/log/ai-response', { params }),
  get: (id) => api.get(`/log/ai-response/${id}`),
  delete: (id) => api.delete(`/log/ai-response/${id}`),
}

export default api
