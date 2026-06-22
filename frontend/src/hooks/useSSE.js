import { useEffect, useRef } from 'react'

export function useSSE(projectId, onEvent, enabled = true) {
  const esRef = useRef(null)
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    if (!projectId || !enabled) {
      esRef.current?.close()
      esRef.current = null
      return
    }

    esRef.current?.close()
    const es = new EventSource(`/api/projects/${projectId}/stream`)
    esRef.current = es

    es.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        if (data?.type === 'stream_end') {
          // Server signals it has no more events — close cleanly to prevent auto-reconnect loop
          es.close()
          esRef.current = null
          return
        }
        onEventRef.current(data)
      } catch {}
    }

    return () => {
      es.close()
      esRef.current = null
    }
  }, [projectId, enabled])
}
