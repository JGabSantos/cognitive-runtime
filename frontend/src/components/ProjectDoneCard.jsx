import { Rocket, GitPullRequest, ExternalLink } from 'lucide-react'
import { Button } from '@/components/ui/button'

export function ProjectDoneCard({ filesCount, githubUrl, prUrl }) {
  return (
    <div className="animate-slide-in rounded-xl border border-primary/20 bg-primary/5 p-4 space-y-3">
      <div className="flex items-center gap-2.5">
        <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-primary/15">
          <Rocket className="w-4 h-4 text-primary" />
        </div>
        <div>
          <p className="text-sm font-semibold text-foreground">
            {prUrl ? 'Pull request opened' : 'Project complete'}
          </p>
          {filesCount != null && (
            <p className="text-xs text-muted-foreground">{filesCount} files generated</p>
          )}
        </div>
      </div>

      {githubUrl && (
        <a href={githubUrl} target="_blank" rel="noreferrer"
          className="flex items-center gap-2 text-xs font-mono text-primary hover:underline">
          <ExternalLink className="w-3 h-3" />
          {githubUrl}
        </a>
      )}

      {prUrl && (
        <Button asChild size="sm" className="w-full sm:w-auto">
          <a href={prUrl} target="_blank" rel="noreferrer">
            <GitPullRequest className="w-4 h-4" />
            Review PR on GitHub
          </a>
        </Button>
      )}
    </div>
  )
}
