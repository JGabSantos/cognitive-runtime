import { useRef } from 'react'
import { Send, Loader2, GitBranch } from 'lucide-react'
import { Textarea } from '@/components/ui/textarea'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export function MessageInput({ onSend, busy, hasProject, pushToGithub, onToggleGithub }) {
  const ref = useRef(null)

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  function submit() {
    const val = ref.current?.value.trim()
    if (!val || busy) return
    ref.current.value = ''
    ref.current.style.height = 'auto'
    onSend(val)
  }

  function handleInput() {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 140) + 'px'
  }

  return (
    <div className="p-4 border-t border-border bg-card flex-shrink-0">
      <div className="flex gap-3 items-end max-w-4xl mx-auto">
        <Textarea
          ref={ref}
          rows={1}
          disabled={busy}
          placeholder={hasProject ? 'Describe a modification…' : 'Describe the project you want to build…'}
          onKeyDown={handleKeyDown}
          onInput={handleInput}
          className="flex-1 min-h-[44px] max-h-[140px] py-2.5"
        />

        {/* GitHub toggle — only for new projects */}
        {!hasProject && (
          <button
            type="button"
            onClick={onToggleGithub}
            title={pushToGithub ? 'Push to GitHub: ON' : 'Push to GitHub: OFF'}
            className={cn(
              'flex items-center gap-1.5 h-11 px-3 rounded-xl border text-xs font-medium transition-colors flex-shrink-0',
              pushToGithub
                ? 'border-primary/50 bg-primary/10 text-primary'
                : 'border-border bg-transparent text-muted-foreground hover:text-foreground hover:border-border/80'
            )}
          >
            <GitBranch className="w-4 h-4" />
            <span className="hidden sm:inline">GitHub</span>
          </button>
        )}

        <Button onClick={submit} disabled={busy} size="icon" className="h-11 w-11 flex-shrink-0">
          {busy
            ? <Loader2 className="w-4 h-4 animate-spin" />
            : <Send className="w-4 h-4" />
          }
        </Button>
      </div>

      {!hasProject && (
        <p className="text-xs text-muted-foreground/40 text-center mt-2">
          {pushToGithub
            ? 'Files will be written locally and pushed to a new GitHub repository.'
            : 'Files will be written locally only. Enable GitHub to push to a repository.'}
        </p>
      )}
    </div>
  )
}
