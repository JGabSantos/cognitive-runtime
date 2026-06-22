import * as React from 'react'
import { cva } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium transition-colors',
  {
    variants: {
      variant: {
        default: 'border-transparent bg-primary/20 text-primary',
        secondary: 'border-transparent bg-secondary text-secondary-foreground',
        destructive: 'border-transparent bg-destructive/20 text-destructive-foreground',
        outline: 'border-border text-foreground',
        success: 'border-transparent bg-green-500/15 text-green-400',
        warning: 'border-transparent bg-yellow-500/15 text-yellow-400',
        running: 'border-transparent bg-yellow-500/15 text-yellow-400',
        done: 'border-transparent bg-green-500/15 text-green-400',
        failed: 'border-transparent bg-red-500/15 text-red-400',
        queued: 'border-transparent bg-muted text-muted-foreground',
        cancelled: 'border-transparent bg-muted/60 text-muted-foreground/70',
      },
    },
    defaultVariants: { variant: 'default' },
  }
)

function Badge({ className, variant, ...props }) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
