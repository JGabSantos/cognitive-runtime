import { useState, useCallback } from 'react'

export function useProjects() {
  const [projects, setProjects] = useState([])
  const [loading, setLoading] = useState(false)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch('/api/projects')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setProjects(data)
      return data
    } catch (e) {
      console.error('Failed to load projects', e)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  return { projects, loading, refresh }
}
