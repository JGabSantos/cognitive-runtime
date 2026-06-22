import { useState, useEffect, useCallback, useRef } from 'react'
import { Sidebar } from '@/components/Sidebar'
import { Header } from '@/components/Header'
import { Feed } from '@/components/Feed'
import { MessageInput } from '@/components/MessageInput'
import { Toaster } from '@/components/Toaster'
import { UsageModal } from '@/components/UsageModal'
import { useProjects } from '@/hooks/useProjects'
import { useSSE } from '@/hooks/useSSE'
import { useToast } from '@/hooks/use-toast'
import { useTheme } from '@/hooks/useTheme'

export default function App() {
  const { projects, refresh: refreshProjects } = useProjects()
  const { toasts, toast, dismiss } = useToast()
  const { theme, toggle: toggleTheme } = useTheme()

  const [currentId, setCurrentId] = useState(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [feedItems, setFeedItems] = useState([])
  const [busy, setBusy] = useState(false)
  const [pushToGithub, setPushToGithub] = useState(false)
  const [usageOpen, setUsageOpen] = useState(false)
  const renderedFilesRef = useRef(new Set())

  const currentProject = projects.find(p => p.id === currentId) ?? null

  useEffect(() => { refreshProjects() }, [refreshProjects])

  const handleEvent = useCallback((data) => {
    if (!data || data.type === 'ping') return

    if (data.type === 'user_message') {
      setFeedItems(prev => [...prev, { id: `msg-${Date.now()}`, type: 'user_message', data }])
      return
    }

    if (data.type === 'task_created' || data.type === 'task_snapshot') {
      const taskData = { ...data, status: data.type === 'task_snapshot' ? data.status : 'queued' }
      const itemId = `task-${data.task_id}`
      setFeedItems(prev => {
        const existing = prev.findIndex(i => i.id === itemId)
        if (existing !== -1) {
          const next = [...prev]
          next[existing] = { id: itemId, type: 'task', data: { ...next[existing].data, ...taskData } }
          return next
        }
        return [...prev, { id: itemId, type: 'task', data: taskData }]
      })
      if (data.type === 'task_snapshot' && data.status === 'done' && data.output_data?.files) {
        for (const f of data.output_data.files) {
          const fId = `file-${data.task_id}-${f.path}`
          if (!renderedFilesRef.current.has(fId)) {
            renderedFilesRef.current.add(fId)
            setFeedItems(prev => [...prev, { id: fId, type: 'file', data: { ...f, system: data.system_name, llm: data.agent } }])
          }
        }
      }
      return
    }

    if (data.type === 'task_started') {
      setFeedItems(prev => prev.map(i =>
        i.id === `task-${data.task_id}` ? { ...i, data: { ...i.data, status: 'running' } } : i
      ))
      return
    }

    if (data.type === 'task_done') {
      setFeedItems(prev => prev.map(i =>
        i.id === `task-${data.task_id}` ? { ...i, data: { ...i.data, status: 'done', ...data } } : i
      ))
      if (data.task_type === 'validate') {
        setFeedItems(prev => [...prev, {
          id: `val-${data.task_id}`,
          type: 'validation',
          data: { passed: data.passed, system: data.system, report: data.report },
        }])
      }
      if (data.task_type === 'plan' && data.project_name) refreshProjects()
      return
    }

    if (data.type === 'task_failed') {
      setFeedItems(prev => prev.map(i =>
        i.id === `task-${data.task_id}` ? { ...i, data: { ...i.data, status: 'failed' } } : i
      ))
      if (data.error) toast({ title: 'Task failed', description: data.error, variant: 'destructive' })
      return
    }

    if (data.type === 'file') {
      const fId = `file-${data.task_id}-${data.path}`
      if (!renderedFilesRef.current.has(fId)) {
        renderedFilesRef.current.add(fId)
        setFeedItems(prev => [...prev, { id: fId, type: 'file', data }])
      }
      return
    }

    if (data.type === 'status') {
      setFeedItems(prev => [...prev, { id: `status-${Date.now()}`, type: 'status', data }])
      return
    }

    if (data.type === 'project_failed') {
      setBusy(false)
      setFeedItems(prev => [...prev, { id: `failed-${Date.now()}`, type: 'project_failed', data }])
      refreshProjects()
      return
    }

    if (data.type === 'project_done') {
      setBusy(false)
      setFeedItems(prev => [...prev, { id: `done-${Date.now()}`, type: 'project_done', data }])
      toast({
        title: data.pr_url ? 'Pull request opened!' : 'Project complete!',
        description: `${data.files_count ?? ''} files generated`.trim(),
        variant: 'success',
      })
      refreshProjects()
      return
    }

    if (data.type === 'project_cancelled') {
      setBusy(false)
      setFeedItems(prev => [...prev, { id: `cancelled-${Date.now()}`, type: 'project_cancelled', data }])
      refreshProjects()
      return
    }
  }, [toast, refreshProjects])

  useSSE(currentId, handleEvent, !!currentId)

  async function openProject(id) {
    setCurrentId(id)
    setFeedItems([])
    renderedFilesRef.current = new Set()
    const freshProjects = await refreshProjects()
    const p = freshProjects?.find(x => x.id === id) ?? projects.find(x => x.id === id)
    if (p) {
      setBusy(p.status === 'running')
      if (p.status === 'failed') {
        setFeedItems([{ id: 'init-failed', type: 'project_failed', data: {} }])
      } else if (p.status === 'cancelled') {
        setFeedItems([{ id: 'init-cancelled', type: 'project_cancelled', data: {} }])
      }
    }
  }

  function newProject() {
    setCurrentId(null)
    setFeedItems([])
    renderedFilesRef.current = new Set()
    setBusy(false)
  }

  async function send(content) {
    setBusy(true)
    try {
      if (!currentId) {
        const res = await fetch('/api/projects', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ objective: content, push_to_github: pushToGithub }),
        })
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        const data = await res.json()
        setCurrentId(data.id)
        await refreshProjects()
      } else {
        setFeedItems(prev => [...prev, { id: `msg-${Date.now()}`, type: 'user_message', data: { content } }])
        const res = await fetch(`/api/projects/${currentId}/messages`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ content }),
        })
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
      }
    } catch (e) {
      setBusy(false)
      toast({ title: 'Error', description: e.message, variant: 'destructive' })
    }
  }

  async function deleteProject(id) {
    try {
      const res = await fetch(`/api/projects/${id}`, { method: 'DELETE' })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      if (currentId === id) newProject()
      await refreshProjects()
      toast({ title: 'Project deleted', variant: 'default' })
    } catch (e) {
      toast({ title: 'Delete failed', description: e.message, variant: 'destructive' })
    }
  }

  async function retry() {
    if (!currentId) return
    setBusy(true)
    try {
      await fetch(`/api/projects/${currentId}/retry`, { method: 'POST' })
      await refreshProjects()
    } catch (e) {
      setBusy(false)
      toast({ title: 'Retry failed', description: e.message, variant: 'destructive' })
    }
  }

  async function cancel() {
    if (!currentId) return
    try {
      await fetch(`/api/projects/${currentId}/cancel`, { method: 'POST' })
      setBusy(false)
      await refreshProjects()
      toast({ title: 'Project cancelled', variant: 'default' })
    } catch (e) {
      toast({ title: 'Cancel failed', description: e.message, variant: 'destructive' })
    }
  }

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar
        projects={projects}
        currentId={currentId}
        onSelect={openProject}
        onNew={newProject}
        onDelete={deleteProject}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />
      <main className="flex flex-col flex-1 min-w-0">
        <Header
          project={currentProject}
          busy={busy}
          onCancel={cancel}
          theme={theme}
          onToggleTheme={toggleTheme}
          onOpenMenu={() => setSidebarOpen(true)}
          onOpenUsage={() => setUsageOpen(true)}
        />
        <Feed
          items={feedItems}
          hasProject={!!currentId}
          onExample={(ex) => { newProject(); setTimeout(() => send(ex), 0) }}
          onRetry={retry}
        />
        <MessageInput
          onSend={send}
          busy={busy}
          hasProject={!!currentId}
          pushToGithub={pushToGithub}
          onToggleGithub={() => setPushToGithub(v => !v)}
        />
      </main>
      <Toaster toasts={toasts} onDismiss={dismiss} />
      {usageOpen && <UsageModal onClose={() => setUsageOpen(false)} />}
    </div>
  )
}
