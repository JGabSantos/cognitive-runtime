import { useState } from 'react'
import { ChevronDown, ChevronRight, FileCode2 } from 'lucide-react'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism'
import { AGENT_LABEL, EXT_LANG, fileExt } from '@/lib/utils'
import { cn } from '@/lib/utils'

export function FileViewer({ path, content, system, llm }) {
  const [open, setOpen] = useState(false)
  const language = EXT_LANG[fileExt(path.split('/').pop() || path)] ?? 'text'
  const agentLabel = llm ? AGENT_LABEL[llm] : null
  const fileName = path.split('/').pop()
  const dir = path.includes('/') ? path.substring(0, path.lastIndexOf('/') + 1) : ''

  return (
    <div className={cn('animate-slide-in rounded-xl border border-border bg-card overflow-hidden transition-all', open && 'border-primary/20')}>
      <button
        onClick={() => setOpen(v => !v)}
        className="w-full flex items-center gap-3 px-4 py-3 hover:bg-accent/50 transition-colors text-left group"
      >
        <FileCode2 className="w-3.5 h-3.5 text-primary/60 flex-shrink-0" />
        <div className="flex-1 min-w-0 flex items-baseline gap-1">
          <span className="text-xs text-muted-foreground font-mono truncate">{dir}</span>
          <span className="text-sm font-mono font-medium text-foreground truncate">{fileName}</span>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          {agentLabel && <span className="text-xs text-muted-foreground hidden group-hover:block">{agentLabel}</span>}
          {system && <span className="text-xs text-muted-foreground/60">{system}</span>}
          {open ? <ChevronDown className="w-3.5 h-3.5 text-muted-foreground" /> : <ChevronRight className="w-3.5 h-3.5 text-muted-foreground" />}
        </div>
      </button>

      {open && (
        <div className="border-t border-border max-h-80 overflow-auto">
          <SyntaxHighlighter
            language={language}
            style={vscDarkPlus}
            customStyle={{
              margin: 0,
              background: 'transparent',
              fontSize: '11px',
              padding: '1rem',
            }}
            showLineNumbers
            lineNumberStyle={{ color: '#4b5563', fontSize: '10px', paddingRight: '1rem', userSelect: 'none' }}
          >
            {content}
          </SyntaxHighlighter>
        </div>
      )}
    </div>
  )
}
