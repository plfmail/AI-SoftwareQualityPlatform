import React, { useState, useEffect, useRef, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { flushSync } from 'react-dom'
import { Input, Button, List, Typography, Spin, message, Popconfirm, Empty, Space, Upload, Tooltip } from 'antd'
import { SendOutlined, PlusOutlined, DeleteOutlined, RobotOutlined, UserOutlined, MessageOutlined, CloudUploadOutlined, DownloadOutlined } from '@ant-design/icons'
import { chatApi } from '../services/api'

const { Text } = Typography
const { TextArea } = Input

export default function ChatPanel({ serviceType = 'playwright' }) {
  const { t } = useTranslation()
  const [convList, setConvList] = useState([])
  const [activeConv, setActiveConv] = useState(null)
  const [messages, setMessages] = useState([])
  const [inputVal, setInputVal] = useState('')
  const [loading, setLoading] = useState(false)
  const [streaming, setStreaming] = useState(false)
  const [streamText, setStreamText] = useState('')
  const msgEndRef = useRef(null)
  const listRaf = useRef(null)

  const scrollToBottom = () => {
    if (listRaf.current) cancelAnimationFrame(listRaf.current)
    listRaf.current = requestAnimationFrame(() => {
      msgEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    })
  }

  useEffect(() => { scrollToBottom() }, [messages, streamText])

  const loadConversations = useCallback(async () => {
    try {
      const res = await chatApi.listConversations(serviceType)
      if (res.success) setConvList(res.conversations || [])
    } catch { /* ignore */ }
  }, [serviceType])

  useEffect(() => { loadConversations() }, [loadConversations])

  const selectConv = async (conv) => {
    setActiveConv(conv)
    setStreamText('')
    try {
      const res = await chatApi.getMessages(conv.conversation_id)
      if (res.success) setMessages(res.messages || [])
    } catch { setMessages([]) }
  }

  const newConv = async () => {
    try {
      const res = await chatApi.createConversation({ service_type: serviceType })
      if (res.success) {
        await loadConversations()
        selectConv(res.conversation)
      }
    } catch { message.error(t('playwright.chatpanel.createConvFailed')) }
  }

  const deleteConv = async (id) => {
    try {
      await chatApi.deleteConversation(id)
      if (activeConv?.conversation_id === id) {
        setActiveConv(null)
        setMessages([])
      }
      loadConversations()
    } catch { message.error(t('playwright.chatpanel.deleteFailed')) }
  }

  const sendMsg = async () => {
    const content = inputVal.trim()
    if (!content || !activeConv || streaming) return
    setInputVal('')
    setLoading(true)

    const userMsg = { role: 'user', content }
    setMessages(prev => [...prev, userMsg])

    try {
      const streamRes = await chatApi.sendMessageStream(activeConv.conversation_id, {
        content, service_type: serviceType
      })

      if (streamRes.ok && streamRes.body) {
        setStreaming(true)
        setStreamText('')
        const reader = streamRes.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        let fullText = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop() || ''
          for (const line of lines) {
            if (!line.startsWith('data: ')) continue
            try {
              const d = JSON.parse(line.slice(6))
              if (d.chunk) {
                fullText += d.chunk
                flushSync(() => setStreamText(fullText))
              }
              if (d.done) {
                setMessages(prev => [...prev, d.message])
                setStreamText('')
              }
              if (d.error) {
                message.error(t('playwright.chatpanel.aiReplyFailed') + d.error)
              }
            } catch {}
          }
        }
      } else {
        const res = await chatApi.sendMessage(activeConv.conversation_id, {
          content, service_type: serviceType
        })
        if (res.success) {
          setMessages(prev => [...prev, res.message])
        }
      }
    } catch {
      message.error(t('playwright.chatpanel.sendFailed'))
    } finally {
      setStreaming(false)
      setLoading(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMsg()
    }
  }

  const handleFileUpload = (file) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      const text = e.target.result
      setInputVal(prev => prev ? prev + '\n' + text : text)
      message.success(t('playwright.chatpanel.fileImported', { name: file.name }))
    }
    reader.readAsText(file)
    return false
  }

  const downloadAsFile = (content, filename = 'ai_response') => {
    let ext = '.txt'
    const trimmed = content.trim()
    if (trimmed.startsWith('{') || trimmed.startsWith('[')) ext = '.json'
    else if (trimmed.startsWith('<')) ext = '.xml'
    else if (trimmed.startsWith('#')) ext = '.md'
    else if (/^[\w\-.,;:()\s]+,[\w\-.,;:()\s]+/.test(trimmed) && trimmed.includes('\n') && !trimmed.includes('。')) ext = '.csv'
    else if (trimmed.includes('\nimport ') || trimmed.includes('def ') || trimmed.includes('class ') || trimmed.includes('require(')) ext = '.py'
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = filename + ext
    document.body.appendChild(a); a.click()
    document.body.removeChild(a); URL.revokeObjectURL(url)
  }

  return (
    <div style={{ display: 'flex', height: 'calc(100vh - 180px)', gap: 12 }}>
      {/* 对话列表 */}
      <div style={{ width: 220, borderRight: '1px solid #f0f0f0', display: 'flex', flexDirection: 'column' }}>
        <div style={{ padding: '8px 12px', borderBottom: '1px solid #f0f0f0' }}>
          <Button type="primary" icon={<PlusOutlined />} block size="small" onClick={newConv}>
            {t('playwright.chatpanel.newConversation')}
          </Button>
        </div>
        <div style={{ flex: 1, overflowY: 'auto' }}>
          {convList.length === 0 ? (
            <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={t("playwright.chatpanel.noConversations")} style={{ marginTop: 40 }} />
          ) : (
            <List
              size="small"
              dataSource={convList}
              renderItem={item => (
                <div
                  onClick={() => selectConv(item)}
                  style={{
                    padding: '8px 12px', cursor: 'pointer',
                    background: activeConv?.conversation_id === item.conversation_id ? '#e6f4ff' : 'transparent',
                    borderLeft: activeConv?.conversation_id === item.conversation_id ? '3px solid #1890ff' : '3px solid transparent',
                    display: 'flex', justifyContent: 'space-between', alignItems: 'center'
                  }}
                >
                  <Space size={4}>
                    <MessageOutlined style={{ color: '#999', fontSize: 12 }} />
                    <Text ellipsis style={{ maxWidth: 130, fontSize: 13 }}>
                      {item.title || t('playwright.chatpanel.newConversationDefault')}
                    </Text>
                  </Space>
                  <Popconfirm title={t("playwright.chatpanel.confirmDelete")} onConfirm={(e) => { e.stopPropagation(); deleteConv(item.conversation_id) }}>
                    <DeleteOutlined style={{ color: '#ccc', fontSize: 12 }} onClick={e => e.stopPropagation()} />
                  </Popconfirm>
                </div>
              )}
            />
          )}
        </div>
      </div>

      {/* 消息区域 */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
        {!activeConv ? (
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Empty description={t("playwright.chatpanel.selectOrCreate")} />
          </div>
        ) : (
          <>
            <div style={{ flex: 1, overflowY: 'auto', padding: '12px 0' }}>
              {messages.length === 0 && !streamText ? (
                <Empty description={t("playwright.chatpanel.sendMessage")} image={Empty.PRESENTED_IMAGE_SIMPLE} style={{ marginTop: 60 }} />
              ) : (
                messages.map((msg, i) => (
                  <div key={i} style={{ padding: '6px 16px', display: 'flex', gap: 10, alignItems: 'flex-start' }}>
                    <div style={{
                      width: 32, height: 32, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center',
                      background: msg.role === 'user' ? '#1890ff' : '#52c41a',
                      color: '#fff', fontSize: 14, flexShrink: 0
                    }}>
                      {msg.role === 'user' ? <UserOutlined /> : <RobotOutlined />}
                    </div>
                    <div style={{ maxWidth: '80%' }}>
                      <div style={{
                        background: msg.role === 'user' ? '#e6f4ff' : '#f6ffed',
                        padding: '8px 14px', borderRadius: 10,
                        whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 14, lineHeight: 1.6
                      }}>
                        {msg.content}
                      </div>
                      {msg.role === 'assistant' && (
                        <Tooltip title={t("playwright.chatpanel.downloadAsFile")}>
                          <Button size="small" type="text" icon={<DownloadOutlined />} onClick={() => downloadAsFile(msg.content, `ai_response_${i}.txt`)} style={{ marginTop: 4, color: '#999' }} />
                        </Tooltip>
                      )}
                    </div>
                  </div>
                ))
              )}
              {streamText && (
                <div style={{ padding: '6px 16px', display: 'flex', gap: 10, alignItems: 'flex-start' }}>
                  <div style={{
                    width: 32, height: 32, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center',
                    background: '#52c41a', color: '#fff', fontSize: 14, flexShrink: 0
                  }}>
                    <RobotOutlined />
                  </div>
                  <div style={{ maxWidth: '80%' }}>
                    <div style={{
                      background: '#f6ffed', padding: '8px 14px', borderRadius: 10,
                      whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: 14, lineHeight: 1.6
                    }}>
                      {streamText}
                      <Spin size="small" style={{ marginLeft: 6 }} />
                    </div>
                    <Tooltip title={t("playwright.chatpanel.downloadAsFile")}>
                      <Button size="small" type="text" icon={<DownloadOutlined />} onClick={() => downloadAsFile(streamText, 'ai_response.txt')} style={{ marginTop: 4, color: '#999' }} />
                    </Tooltip>
                  </div>
                </div>
              )}
              <div ref={msgEndRef} />
            </div>

            {/* 输入框 */}
            <div style={{ borderTop: '1px solid #f0f0f0', padding: '10px 12px', display: 'flex', gap: 8, alignItems: 'flex-end' }}>
              <Upload accept=".txt,.md,.csv,.json,.xml,.js,.py,.java,.yaml,.yml,.properties" showUploadList={false} beforeUpload={handleFileUpload}>
                <Tooltip title={t("playwright.chatpanel.importTextFile")}>
                  <Button icon={<CloudUploadOutlined />} disabled={streaming} />
                </Tooltip>
              </Upload>
              <TextArea
                value={inputVal}
                onChange={e => setInputVal(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={t("playwright.chatpanel.inputPlaceholder")}
                autoSize={{ minRows: 1, maxRows: 4 }}
                disabled={streaming}
                style={{ flex: 1 }}
              />
              <Button
                type="primary"
                icon={<SendOutlined />}
                onClick={sendMsg}
                loading={loading && !streaming}
                disabled={!inputVal.trim() || streaming}
              />
            </div>
          </>
        )}
      </div>
    </div>
  )
}
