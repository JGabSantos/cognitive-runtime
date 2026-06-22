import { clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs) {
  return twMerge(clsx(inputs))
}

export function esc(s) {
  return String(s ?? '')
}

export function fileExt(path) {
  const parts = path.split('.')
  return parts.length > 1 ? parts.pop().toLowerCase() : 'text'
}

export const EXT_LANG = {
  py: 'python', js: 'javascript', jsx: 'javascript', ts: 'typescript', tsx: 'typescript',
  html: 'html', css: 'css', json: 'json', yaml: 'yaml', yml: 'yaml',
  sh: 'bash', md: 'markdown', txt: 'text', toml: 'toml', sql: 'sql', env: 'text',
}

export const AGENT_LABEL = {
  claude: 'Claude Sonnet',
  deepseek: 'DeepSeek Coder',
  openai: 'o4-mini',
  gemini: 'Gemini',
}

export const STATUS_COLOR = {
  queued: 'text-muted-foreground',
  running: 'text-yellow-400',
  done: 'text-green-400',
  failed: 'text-red-400',
  pending: 'text-muted-foreground',
}

export const PROJECT_STATUS_COLOR = {
  done: 'text-green-400',
  running: 'text-yellow-400',
  failed: 'text-red-400',
  pending: 'text-muted-foreground',
}
