import { Brain, Plus, Circle, CheckCircle2, XCircle, Loader2, Trash2, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { cn } from '@/lib/utils'

const StatusIcon = ({ status, className }) => {
  if (status === 'running') return <Loader2 className={cn('w-3 h-3 animate-spin text-yellow-400', className)} />
  if (status === 'done') return <CheckCircle2 className={cn('w-3 h-3 text-green-400', className)} />
  if (status === 'failed') return <XCircle className={cn('w-3 h-3 text-red-400', className)} />
  return <Circle className={cn('w-3 h-3 text-muted-foreground', className)} />
}

function ProjectItem({ project, active, onClick, onDelete }) {
  const date = new Date(project.created_at)
  const dateStr = isNaN(date) ? '' : date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

  function handleDelete(e) {
    e.stopPropagation()
    onDelete(project.id)
  }

  return (
    <div
      onClick={onClick}
      className={cn(
        'w-full text-left px-3 py-2.5 rounded-lg transition-colors mb-0.5 group cursor-pointer select-none',
        active ? 'bg-accent border border-border' : 'hover:bg-accent/60 border border-transparent'
      )}
    >
      <div className="flex items-start gap-2.5">
        <StatusIcon status={project.status} className="mt-0.5 flex-shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between gap-1">
            <span className="text-sm font-medium text-foreground truncate">
              {project.name || project.id.slice(0, 8)}
            </span>
            <div className="flex items-center gap-1 flex-shrink-0">
              {dateStr && <span className="text-xs text-muted-foreground/50 group-hover:hidden">{dateStr}</span>}
              <button
                onClick={handleDelete}
                className="hidden group-hover:flex items-center justify-center w-5 h-5 rounded hover:bg-destructive/20 hover:text-red-400 text-muted-foreground/40 transition-colors"
                title="Delete project"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function SidebarContent({ projects, currentId, onSelect, onNew, onDelete, onClose }) {
  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-4 flex-shrink-0">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex items-center justify-center w-7 h-7 rounded-lg bg-primary/15">
              <Brain className="w-4 h-4 text-primary" />
            </div>
            <div>
              <h1 className="text-sm font-semibold text-foreground leading-none">Cognitive Runtime</h1>
              <p className="text-xs text-muted-foreground mt-0.5">Multi-agent code generator</p>
            </div>
          </div>
          {/* Close button — only visible on mobile */}
          {onClose && (
            <Button variant="ghost" size="icon" onClick={onClose} className="md:hidden h-7 w-7">
              <X className="w-4 h-4" />
            </Button>
          )}
        </div>
        <Button onClick={() => { onNew(); onClose?.() }} className="w-full" size="sm">
          <Plus className="w-4 h-4" />
          New Project
        </Button>
      </div>

      <Separator />

      <div className="px-2 py-2 flex-shrink-0">
        <p className="text-xs text-muted-foreground/50 uppercase tracking-wider px-2 py-1">
          Projects {projects.length > 0 && `· ${projects.length}`}
        </p>
      </div>

      <ScrollArea className="flex-1 px-2 pb-2">
        {projects.length === 0 ? (
          <p className="text-xs text-muted-foreground/40 text-center py-8 px-4">
            No projects yet. Create one to get started.
          </p>
        ) : (
          projects.map(p => (
            <ProjectItem
              key={p.id}
              project={p}
              active={p.id === currentId}
              onClick={() => { onSelect(p.id); onClose?.() }}
              onDelete={onDelete}
            />
          ))
        )}
      </ScrollArea>
    </div>
  )
}

export function Sidebar({ projects, currentId, onSelect, onNew, onDelete, open, onClose }) {
  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden md:flex w-64 bg-card border-r border-border flex-col flex-shrink-0">
        <SidebarContent
          projects={projects}
          currentId={currentId}
          onSelect={onSelect}
          onNew={onNew}
          onDelete={onDelete}
        />
      </aside>

      {/* Mobile drawer overlay */}
      {open && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-background/80 backdrop-blur-sm" onClick={onClose} />
          <aside className="absolute left-0 top-0 bottom-0 w-72 bg-card border-r border-border flex flex-col shadow-2xl">
            <SidebarContent
              projects={projects}
              currentId={currentId}
              onSelect={onSelect}
              onNew={onNew}
              onDelete={onDelete}
              onClose={onClose}
            />
          </aside>
        </div>
      )}
    </>
  )
}
