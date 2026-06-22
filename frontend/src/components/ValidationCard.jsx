import { CheckCircle2, AlertTriangle } from 'lucide-react'
import { cn } from '@/lib/utils'

export function ValidationCard({ passed, system, score }) {
  return (
    <div className={cn(
      'animate-slide-in flex items-center gap-3 rounded-xl border px-4 py-3 text-sm',
      passed
        ? 'border-green-500/20 bg-green-500/5 text-green-300'
        : 'border-yellow-500/20 bg-yellow-500/5 text-yellow-300'
    )}>
      {passed
        ? <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
        : <AlertTriangle className="w-4 h-4 flex-shrink-0" />
      }
      <span className="flex-1">
        {passed ? 'Validation passed' : 'Validation issues — refining'}
        {system && <span className="text-muted-foreground ml-1.5">{system}</span>}
      </span>
      {score != null && (
        <span className="text-xs text-muted-foreground font-mono">{score}/10</span>
      )}
    </div>
  )
}
