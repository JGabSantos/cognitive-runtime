import { Sun, Moon, Menu, Brain, Square, TrendingUp } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'

const STATUS_VARIANT = {
  done: 'done',
  running: 'running',
  failed: 'failed',
  pending: 'queued',
  cancelled: 'cancelled',
}

export function Header({ project, busy, onCancel, theme, onToggleTheme, onOpenMenu, onOpenUsage }) {
  return (
    <div className="flex items-center gap-3 px-4 py-3 border-b border-border bg-card flex-shrink-0">
      {/* Mobile menu button */}
      <Button variant="ghost" size="icon" className="md:hidden -ml-1 h-8 w-8" onClick={onOpenMenu}>
        <Menu className="w-4 h-4" />
      </Button>

      {/* Mobile brand (shown when no project) */}
      {!project && (
        <div className="flex items-center gap-2 md:hidden">
          <Brain className="w-4 h-4 text-primary/60" />
          <span className="text-sm text-muted-foreground">Cognitive Runtime</span>
        </div>
      )}

      {/* Project info */}
      {project && (
        <div className="flex-1 min-w-0">
          <h2 className="text-sm font-semibold text-foreground truncate">
            {project.name || project.id.slice(0, 8)}
          </h2>
          <p className="text-xs text-muted-foreground/60 font-mono truncate hidden sm:block">{project.id}</p>
        </div>
      )}
      {!project && <div className="flex-1 hidden md:block" />}

      {/* Cancel button — only while running */}
      {busy && project && (
        <Button
          variant="ghost"
          size="sm"
          onClick={onCancel}
          className="h-8 gap-1.5 text-xs text-muted-foreground hover:text-destructive hover:bg-destructive/10 flex-shrink-0"
        >
          <Square className="w-3 h-3 fill-current" />
          <span className="hidden sm:inline">Cancel</span>
        </Button>
      )}

      {/* Usage button */}
      <Button variant="ghost" size="icon" onClick={onOpenUsage} title="Usage & Billing" className="h-8 w-8 flex-shrink-0 ml-auto">
        <TrendingUp className="w-4 h-4" />
      </Button>

      {/* Theme toggle */}
      <Button variant="ghost" size="icon" onClick={onToggleTheme} className="h-8 w-8 flex-shrink-0">
        {theme === 'dark'
          ? <Sun className="w-4 h-4" />
          : <Moon className="w-4 h-4" />
        }
      </Button>

      {project && (
        <Badge variant={STATUS_VARIANT[project.status] ?? 'queued'}>
          {project.status}
        </Badge>
      )}
    </div>
  )
}
