import { useEffect, useRef } from 'react'
import { ScrollArea } from '@/components/ui/scroll-area'
import { TaskCard } from '@/components/TaskCard'
import { FileViewer } from '@/components/FileViewer'
import { ValidationCard } from '@/components/ValidationCard'
import { ProjectDoneCard } from '@/components/ProjectDoneCard'
import { EmptyState } from '@/components/EmptyState'
import { XCircle, RefreshCw, Ban } from 'lucide-react'
import { Button } from '@/components/ui/button'

export function Feed({ items, hasProject, onExample, onRetry }) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [items.length])

  if (!hasProject) {
    return (
      <div className="flex-1 overflow-hidden">
        <EmptyState onExample={onExample} />
      </div>
    )
  }

  return (
    <ScrollArea className="flex-1">
      <div className="p-5 space-y-2.5 min-h-full">
        {items.map((item) => <FeedItem key={item.id} item={item} onRetry={onRetry} />)}
        <div ref={bottomRef} />
      </div>
    </ScrollArea>
  )
}

function FeedItem({ item, onRetry }) {
  const { type, data } = item

  if (type === 'task') {
    return <TaskCard task={data} />
  }

  if (type === 'file') {
    return <FileViewer path={data.path} content={data.content} system={data.system} llm={data.llm} />
  }

  if (type === 'validation') {
    return <ValidationCard passed={data.passed} system={data.system} score={data.report?.quality_score} />
  }

  if (type === 'status') {
    return (
      <p className="animate-fade-in text-xs text-muted-foreground/60 font-mono px-1 py-0.5">
        {data.message}
      </p>
    )
  }

  if (type === 'user_message') {
    return (
      <div className="animate-slide-in flex justify-end">
        <div className="max-w-xl rounded-2xl rounded-tr-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground">
          {data.content}
        </div>
      </div>
    )
  }

  if (type === 'project_done') {
    return <ProjectDoneCard filesCount={data.files_count} githubUrl={data.github_url} prUrl={data.pr_url} />
  }

  if (type === 'project_cancelled') {
    return (
      <div className="animate-slide-in rounded-xl border border-border bg-muted/20 px-4 py-3 flex items-center gap-2.5">
        <Ban className="w-4 h-4 text-muted-foreground flex-shrink-0" />
        <p className="text-sm text-muted-foreground">Generation cancelled</p>
      </div>
    )
  }

  if (type === 'project_failed') {
    return (
      <div className="animate-slide-in rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5 min-w-0">
          <XCircle className="w-4 h-4 text-destructive-foreground flex-shrink-0" />
          <div className="min-w-0">
            <p className="text-sm font-medium text-destructive-foreground">Pipeline failed</p>
            {data.error && <p className="text-xs text-muted-foreground truncate mt-0.5">{data.error}</p>}
          </div>
        </div>
        {onRetry && (
          <Button size="sm" variant="destructive" onClick={onRetry} className="flex-shrink-0">
            <RefreshCw className="w-3.5 h-3.5" />
            Retry
          </Button>
        )}
      </div>
    )
  }

  return null
}
