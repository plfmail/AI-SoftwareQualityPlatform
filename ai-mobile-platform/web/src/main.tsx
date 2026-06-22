import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import axios from 'axios'
import './index.css'
import App from './App.tsx'

// 从 URL query string 提取 token 参数并持久化到 localStorage
const urlParams = new URLSearchParams(window.location.search)
const urlToken = urlParams.get('token')
if (urlToken) {
  localStorage.setItem('authToken', urlToken)
  // 清理 URL 中的 token 参数，仅保留 pathname
  window.history.replaceState({}, '', window.location.pathname)
}

// 设置 axios 全局 Authorization header
const token = localStorage.getItem('authToken')
if (token) {
  axios.defaults.headers.common['Authorization'] = `Bearer ${token}`
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
