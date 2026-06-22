import { useEffect, useRef, useState, useCallback } from 'react'
import io from 'socket.io-client'

/**
 * useWebSocket — JMeter/Nmap 执行状态实时推送
 *
 * 修复说明：
 * - transports 改为 ['websocket', 'polling'] 优先 WebSocket 升级
 * - 增加自动重连（指数退避，最多5次）
 * - onStatusUpdate 使用 ref 保持稳定引用，避免订阅重连
 * - 连接状态暴露 connected + reconnecting 双状态
 */
export function useWebSocket(testId, onStatusUpdate) {
  const socketRef = useRef(null)
  const onStatusUpdateRef = useRef(onStatusUpdate)
  const reconnectCountRef = useRef(0)
  const maxReconnect = 5

  const [connected, setConnected] = useState(false)
  const [reconnecting, setReconnecting] = useState(false)

  // 保持回调引用最新
  useEffect(() => {
    onStatusUpdateRef.current = onStatusUpdate
  }, [onStatusUpdate])

  useEffect(() => {
    if (!testId) return

    const socket = io('/test', {
      transports: ['websocket', 'polling'],
      reconnection: false,  // 手动控制重连
      timeout: 10000,
    })
    socketRef.current = socket

    socket.on('connect', () => {
      setConnected(true)
      setReconnecting(false)
      reconnectCountRef.current = 0
      socket.emit('subscribe', { test_id: testId })
    })

    socket.on('test_status_update', (data) => {
      onStatusUpdateRef.current?.(data)
    })

    socket.on('disconnect', (reason) => {
      setConnected(false)
      if (reason === 'io server disconnect' || reason === 'transport close') {
        // 服务器主动断开或传输关闭，尝试重连
        attemptReconnect()
      }
    })

    socket.on('connect_error', () => {
      setConnected(false)
      attemptReconnect()
    })

    function attemptReconnect() {
      if (reconnectCountRef.current >= maxReconnect) {
        setReconnecting(false)
        return
      }
      setReconnecting(true)
      const delay = Math.min(1000 * 2 ** reconnectCountRef.current, 30000)
      reconnectCountRef.current++
      setTimeout(() => {
        if (socketRef.current?.disconnected) {
          socketRef.current.connect()
        }
      }, delay)
    }

    return () => {
      socket.disconnect()
      socketRef.current = null
    }
  }, [testId])

  return { connected, reconnecting }
}
