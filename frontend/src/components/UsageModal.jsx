import { useEffect, useState } from 'react'
import { X, TrendingUp, Cpu, DollarSign, Wallet } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

const PROVIDER_LABEL = {
  openai: 'OpenAI',
  anthropic: 'Anthropic',
  deepseek: 'DeepSeek',
  google: 'Google',
}

const PROVIDER_COLOR = {
  openai: 'text-emerald-400',
  anthropic: 'text-orange-400',
  deepseek: 'text-blue-400',
  google: 'text-purple-400',
}

function fmt(n) {
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M'
  if (n >= 1_000) return (n / 1_000).toFixed(1) + 'k'
  return String(n)
}

function fmtCost(usd) {
  if (usd === 0) return '$0.00'
  if (usd < 0.001) return '<$0.001'
  return '$' + usd.toFixed(4)
}

function ModelRow({ m }) {
  const color = PROVIDER_COLOR[m.provider] ?? 'text-muted-foreground'
  return (
    <div className="flex items-center gap-3 py-2.5 border-b border-border/50 last:border-0">
      <div className="flex-1 min-w-0">
        <p className="text-sm font-mono text-foreground">{m.model}</p>
        <p className={cn('text-xs', color)}>{PROVIDER_LABEL[m.provider] ?? m.provider}</p>
      </div>
      <div className="text-right text-xs text-muted-foreground space-y-0.5 flex-shrink-0">
        <p>↑ {fmt(m.input_tokens)} in · {fmt(m.output_tokens)} out</p>
        <p className="font-medium text-foreground">{fmtCost(m.cost_usd)}</p>
      </div>
    </div>
  )
}

export function UsageModal({ onClose }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch('/api/usage')
      .then(r => r.ok ? r.json() : Promise.reject(r.status))
      .then(setData)
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [])

  const balance = data?.deepseek_balance
  const models = data?.models ?? []
  const totalCost = data?.total_cost_usd ?? 0

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={onClose} />

      {/* Panel */}
      <div className="relative bg-card border border-border rounded-t-2xl sm:rounded-2xl shadow-2xl w-full sm:max-w-md max-h-[80vh] flex flex-col animate-slide-in">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-border flex-shrink-0">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-primary" />
            <span className="text-sm font-semibold">Usage & Billing</span>
          </div>
          <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onClose}>
            <X className="w-4 h-4" />
          </Button>
        </div>

        {/* Content */}
        <div className="overflow-y-auto flex-1 p-5 space-y-5">
          {loading && (
            <p className="text-sm text-muted-foreground text-center py-8">Loading...</p>
          )}
          {error && (
            <p className="text-sm text-destructive-foreground text-center py-8">Failed to load: {error}</p>
          )}

          {data && (
            <>
              {/* DeepSeek balance */}
              {balance && (
                <div className="rounded-xl border border-border bg-muted/20 p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <Wallet className="w-3.5 h-3.5 text-blue-400" />
                    <span className="text-xs font-medium text-muted-foreground uppercase tracking-wide">DeepSeek Balance</span>
                  </div>
                  <div className="flex items-baseline gap-1.5">
                    <span className="text-2xl font-bold text-foreground">{balance.total_balance}</span>
                    <span className="text-sm text-muted-foreground">{balance.currency}</span>
                  </div>
                  {parseFloat(balance.granted_balance) > 0 && (
                    <p className="text-xs text-muted-foreground mt-1">
                      {balance.granted_balance} granted · {balance.topped_up_balance} topped up
                    </p>
                  )}
                </div>
              )}

              {/* Total cost */}
              <div className="rounded-xl border border-border bg-muted/20 p-4">
                <div className="flex items-center gap-2 mb-2">
                  <DollarSign className="w-3.5 h-3.5 text-emerald-400" />
                  <span className="text-xs font-medium text-muted-foreground uppercase tracking-wide">Estimated API Cost</span>
                </div>
                <div className="flex items-baseline gap-1.5">
                  <span className="text-2xl font-bold text-foreground">{fmtCost(totalCost)}</span>
                  <span className="text-xs text-muted-foreground">all time</span>
                </div>
                <p className="text-xs text-muted-foreground/60 mt-1">Based on token counts × public pricing</p>
              </div>

              {/* Per-model breakdown */}
              {models.length > 0 ? (
                <div className="rounded-xl border border-border bg-muted/20 p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <Cpu className="w-3.5 h-3.5 text-muted-foreground" />
                    <span className="text-xs font-medium text-muted-foreground uppercase tracking-wide">By Model</span>
                  </div>
                  {models.map(m => <ModelRow key={m.model} m={m} />)}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground text-center py-4">
                  No usage recorded yet. Run a project to see token data.
                </p>
              )}

              {/* Disclaimer */}
              <p className="text-xs text-muted-foreground/40 text-center">
                Anthropic and Google do not expose balance via API. DeepSeek balance is live.
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
