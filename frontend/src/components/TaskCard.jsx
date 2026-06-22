import { Clock, Loader2, CheckCircle2, XCircle, Bot } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { AGENT_LABEL } from '@/lib/utils'
import { cn } from '@/lib/utils'

const TYPE_LABEL = {
  plan: 'Planning',
  generate: 'Generating',
  validate: 'Validating',
  refine: 'Refining',
  write: 'Writing files',
}

const StatusIcon = ({ status }) => {
  if (status === 'running') return <Loader2 className="w-3.5 h-3.5 animate-spin text-yellow-400" />
  if (status === 'done') return <CheckCircle2 className="w-3.5 h-3.5 text-green-400" />
  if (status === 'failed') return <XCircle className="w-3.5 h-3.5 text-red-400" />
  return <Clock className="w-3.5 h-3.5 text-muted-foreground" />
}

export function TaskCard({ task }) {
  const { status, task_type, system, agent, files } = task
  const label = system ? `${TYPE_LABEL[task_type] ?? task_type} · ${system}` : (TYPE_LABEL[task_type] ?? task_type)
  const agentLabel = AGENT_LABEL[agent]

  return (
    <div className={cn(
      'animate-slide-in rounded-xl border bg-card p-3.5 transition-all',
      status === 'running' && 'border-yellow-500/20 bg-yellow-500/5',
      status === 'done' && 'border-green-500/10',
      status === 'failed' && 'border-red-500/20 bg-red-500/5',
      status === 'queued' && 'border-border opacity-70',
    )}>
      <div className="flex items-center gap-2.5">
        <StatusIcon status={status} />
        <span className="text-sm font-medium text-foreground font-mono flex-1 truncate">{label}</span>
        {agentLabel && (
          <div className="flex items-center gap-1 text-xs text-muted-foreground">
            <Bot className="w-3 h-3" />
            <span>{agentLabel}</span>
          </div>
        )}
        <Badge variant={status}>{status}</Badge>
      </div>
      {files && files.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {files.map(f => (
            <span key={f} className="text-xs font-mono text-muted-foreground bg-muted/40 px-1.5 py-0.5 rounded">{f}</span>
          ))}
        </div>
      )}
    </div>
  )
}
