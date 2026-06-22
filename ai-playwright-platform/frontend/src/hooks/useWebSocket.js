import { useEffect, useRef, useState } from 'react'
import io from 'socket.io-client'

export function useWebSocket(testId, onStatusUpdate) {
  const socketRef = useRef(null)
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    if (!testId) return

    socketRef.current = io('/test')

    socketRef.current.on('connect', () => {
      setConnected(true)
      socketRef.current.emit('subscribe', { test_id: testId })
    })

    socketRef.current.on('disconnect', () => {
      setConnected(false)
    })

    socketRef.current.on('test_status_update', (data) => {
      if (onStatusUpdate) {
        onStatusUpdate(data)
      }
    })

    return () => {
      if (socketRef.current) {
        socketRef.current.disconnect()
      }
    }
  }, [testId])

  return { connected }
}
