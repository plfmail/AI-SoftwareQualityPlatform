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
      // SSO 模式：Token 失效时跳转 Portal 重新登录
      window.location.href = 'http://127.0.0.1:3003'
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
  update: (id, data) => api.put(`/script/${id}`, data),
  delete: (id) => api.delete(`/script/${id}`),
  parseFile: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/script/parse', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
  // 模板管理 API (V2 已废弃 — 后端端点已删除，返回 404)
  // 使用 JmeterScript + JmeterScriptVersion 替代
  createTemplate: (data) => api.post('/script/template', data),
  getTemplate: (id) => api.get(`/script/template/${id}`),
  listTemplates: (params) => api.get('/script/templates', { params }),
  updateTemplate: (id, data) => api.put(`/script/template/${id}`, data),
  createVersion: (templateId, data) => api.post(`/script/template/${templateId}/version`, data),
  listVersions: (templateId) => api.get(`/script/template/${templateId}/versions`),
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
  batchGenerate: (data) => api.post('/script/batch-generate', data),
  batchGenResult: (batchId) => api.get(`/script/batch-result/${batchId}`),
  batchGenList: () => api.get('/script/batch-list'),
  batchStop: (batchId) => api.post(`/script/batch-stop/${batchId}`)
}

// 测试执行相关 API
export const executeApi = {
  start: (data) => api.post('/execute/start', data),
  status: (testId) => api.get(`/execute/status/${testId}`),
  list: () => api.get('/execute/list'),
  stop: (testId) => api.post(`/execute/stop/${testId}`),
  batchExecute: (data) => api.post('/execute/batch-execute', data),
  batchResult: (batchId) => api.get(`/execute/batch-result/${batchId}`),
  batchList: () => api.get('/execute/batch-list'),
  batchStop: (batchId) => api.post(`/execute/batch-stop/${batchId}`)
}

// 报告相关 API
export const reportApi = {
  list: (params) => api.get('/report/list', { params }),
  view: (reportId) => api.get(`/report/view/${reportId}`),
  delete: (reportId) => api.delete(`/report/delete/${reportId}`),
  download: (reportId) => `${API_BASE}/report/download/${reportId}`,
  downloadCsv: (reportId) => `${API_BASE}/report/download/csv/${reportId}`
}

// 测试数据相关 API
export const dataApi = {
  list: () => api.get('/data/list'),
  generate: (data) => api.post('/data/generate', data),
  preview: (dataId) => api.get(`/data/preview/${dataId}`),
  upload: (formData) => api.post('/data/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }),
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
  testJMeter: (data) => api.post('/config/test/jmeter', data),
  saveJMeter: (data) => api.post('/config/save/jmeter', data),
  testNmap: (data) => api.post('/config/test/nmap', data),
  saveNmap: (data) => api.post('/config/save/nmap', data),
  export: () => api.get('/config/export'),
  import: (data) => api.post('/config/import', data),
  // 数据库配置
  testDatabase: (data) => api.post('/config/db/test', data),
  saveDatabase: (data) => api.post('/config/db/save', data),
  getDatabaseConfig: () => api.get('/config/db/config'),
  listDatabases: (data) => api.post('/config/db/databases', data)
}

// Nmap 扫描相关 API
export const nmapApi = {
  generate: (data) => api.post('/nmap/generate', data),
  list: (keyword) => api.get(`/nmap/list${keyword ? '?keyword=' + encodeURIComponent(keyword) : ''}`),
  delete: (id) => api.delete(`/nmap/${id}`),
  get: (id) => api.get(`/nmap/${id}`),
  import: (data) => {
    if (data instanceof FormData) {
      return api.post('/nmap/import', data, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
    }
    return api.post('/nmap/import', data)
  },
  execute: (data) => api.post('/nmap/execute', data),
  tasks: (limit) => api.get(`/nmap/tasks${limit ? '?limit=' + limit : ''}`),
  stop: (executionId) => api.post(`/nmap/stop/${executionId}`),
  result: (executionId) => api.get(`/nmap/result/${executionId}`),
  status: (executionId) => api.get(`/nmap/status/${executionId}`),
  generateApiTest: (data) => api.post('/nmap/generate-api-test', data),
  reportList: (params) => api.get('/nmap/reports/list', { params }),
  reportGet: (id) => api.get(`/nmap/reports/${id}`),
  reportDownload: (id) => `${API_BASE}/nmap/reports/${id}/download`,
  batchExecute: (data) => api.post('/nmap/batch-execute', data),
  batchGenerate: (data) => api.post('/nmap/batch-generate', data),
  batchList: () => api.get('/nmap/batch-list'),
  batchStop: (batchId) => api.post(`/nmap/batch-stop/${batchId}`),
  batchResult: (batchId) => api.get(`/nmap/batch-result/${batchId}`)
}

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

// 认证相关 API（SSO 模式：子平台信任 Portal JWT，后端无需本地登录）
export const authApi = {
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me'),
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
  listConversations: (serviceType = 'jmeter') => api.get(`/chat/conversations?service_type=${serviceType}`),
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
