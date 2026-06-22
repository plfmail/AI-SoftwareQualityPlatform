import { useState, useEffect, useCallback } from 'react'
import { executeApi } from '../services/api'

export function useTestStatus(testId) {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)

  const fetchStatus = useCallback(async () => {
    if (!testId) return
    setLoading(true)
    try {
      const res = await executeApi.status(testId)
      if (res.success) {
        setStatus(res.data)
      }
    } catch (error) {
      console.error('获取状态失败:', error)
    } finally {
      setLoading(false)
    }
  }, [testId])

  useEffect(() => {
    fetchStatus()
    const interval = setInterval(fetchStatus, 3000)
    return () => clearInterval(interval)
  }, [fetchStatus])

  return { status, loading, refetch: fetchStatus }
}
