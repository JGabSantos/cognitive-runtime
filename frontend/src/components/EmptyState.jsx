import { Brain, Zap, GitBranch } from 'lucide-react'

const EXAMPLES = [
  'A REST API for a task manager with user auth and PostgreSQL',
  'A CLI tool that watches a folder and auto-compresses images',
  'A Discord bot that tracks daily standup answers',
]

export function EmptyState({ onExample }) {
  return (
    <div className="flex flex-col items-center justify-center h-full gap-8 px-8 text-center">
      <div className="flex items-center justify-center w-16 h-16 rounded-2xl bg-primary/10 border border-primary/20">
        <Brain className="w-8 h-8 text-primary" />
      </div>

      <div className="space-y-2 max-w-sm">
        <h3 className="text-base font-semibold text-foreground">Describe what you want to build</h3>
        <p className="text-sm text-muted-foreground leading-relaxed">
          The system will plan, generate, validate, and push your code to GitHub automatically.
        </p>
      </div>

      <div className="w-full max-w-md space-y-2">
        <p className="text-xs text-muted-foreground uppercase tracking-wider mb-3">Try an example</p>
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            onClick={() => onExample(ex)}
            className="w-full text-left px-4 py-3 rounded-xl border border-border bg-card hover:bg-accent hover:border-primary/30 transition-colors text-sm text-muted-foreground hover:text-foreground group"
          >
            <div className="flex items-start gap-3">
              <Zap className="w-3.5 h-3.5 mt-0.5 flex-shrink-0 text-primary/50 group-hover:text-primary transition-colors" />
              <span>{ex}</span>
            </div>
          </button>
        ))}
      </div>

      <div className="flex items-center gap-4 text-xs text-muted-foreground/50">
        <div className="flex items-center gap-1.5">
          <GitBranch className="w-3 h-3" />
          <span>Auto GitHub push</span>
        </div>
        <span>·</span>
        <span>Multi-LLM pipeline</span>
        <span>·</span>
        <span>Real-time streaming</span>
      </div>
    </div>
  )
}
