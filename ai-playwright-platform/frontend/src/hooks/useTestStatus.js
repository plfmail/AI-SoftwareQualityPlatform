import { useState, useEffect, useCallback } from 'react'
import { playwrightApi } from '../services/api'

export function useTestStatus(testId) {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)

  const fetchStatus = useCallback(async () => {
    if (!testId) return
    setLoading(true)
    try {
      const res = await playwrightApi.status(testId)
      if (res.success) {
        setStatus(res.data)
      }
    } catch (error) {
      console.error('Failed to fetch status:', error)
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
