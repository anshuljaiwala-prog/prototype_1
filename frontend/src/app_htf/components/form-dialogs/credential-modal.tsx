// @ts-nocheck
import { useState, useEffect } from 'react'
import { Copy, Check, Eye, EyeOff, ShieldCheck, KeyRound, Server } from 'lucide-react'
import { Dialog, Button, Badge } from '../ui'
import { apiAuthHeaders } from '../../lib/api'

interface CredentialModalProps {
  open: boolean
  onClose: () => void
  connectionId: string | null
  connectionName: string
}

export function CredentialModal({ open, onClose, connectionId, connectionName }: CredentialModalProps) {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showKey, setShowKey] = useState(false)
  const [showSecret, setShowSecret] = useState(false)
  const [copiedKey, setCopiedKey] = useState(false)
  const [copiedSecret, setCopiedSecret] = useState(false)

  // Credentials are masked unless the operator explicitly reveals them.
  const loadCredentials = (reveal: boolean) => {
    if (!connectionId) return
    setLoading(true)
    setError(null)
    fetch(`/api/connections/${encodeURIComponent(connectionId)}/reveal${reveal ? '?reveal=true' : ''}`, {
      headers: apiAuthHeaders(),
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Server returned ${res.status}`)
        return res.json()
      })
      .then((json) => {
        setData(json.connection)
        setLoading(false)
      })
      .catch((err) => {
        setError(err.message || 'Failed to retrieve connection credentials')
        setLoading(false)
      })
  }

  useEffect(() => {
    if (!open || !connectionId) {
      setData(null)
      setError(null)
      setShowKey(false)
      setShowSecret(false)
      return
    }
    loadCredentials(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, connectionId])

  const copyToClipboard = (text: string, isSecret = false) => {
    if (!text) return
    navigator.clipboard.writeText(text)
    if (isSecret) {
      setCopiedSecret(true)
      setTimeout(() => setCopiedSecret(false), 2000)
    } else {
      setCopiedKey(true)
      setTimeout(() => setCopiedKey(false), 2000)
    }
  }

  const rawKey = data?.apiKey || data?.keyMasked || 'None configured'
  const rawSecret = data?.apiSecret || 'None configured'

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={`Connection Credentials: ${connectionName}`}
      description="Operator credential inspection & active venue parameters."
      width={520}
      footer={
        <Button variant="primary" onClick={onClose}>
          Done
        </Button>
      }
    >
      {loading ? (
        <div className="flex h-36 items-center justify-center">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-accent border-t-transparent" />
        </div>
      ) : error ? (
        <div className="rounded-card border border-danger/30 bg-danger-soft p-4 text-xs text-danger">
          {error}
        </div>
      ) : data ? (
        <div className="grid gap-4">
          <div className="flex items-center justify-between rounded-card border border-line bg-surface-2 p-3">
            <div className="flex items-center gap-2.5">
              <span className="grid size-8 place-items-center rounded-[8px] border border-line bg-surface text-muted">
                <Server className="size-4" />
              </span>
              <div>
                <p className="text-[13.5px] font-medium text-fg">{data.name}</p>
                <p className="text-[11.5px] text-faint">{data.exchange}</p>
              </div>
            </div>
            <Badge tone={data.status === 'connected' ? 'success' : 'neutral'} dot>
              {data.status || 'active'}
            </Badge>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-card border border-line p-2.5">
              <span className="text-faint">Category</span>
              <p className="mt-0.5 font-medium uppercase text-fg">{data.category || 'stock_data'}</p>
            </div>
            <div className="rounded-card border border-line p-2.5">
              <span className="text-faint">Mode / Environment</span>
              <p className="mt-0.5 font-medium uppercase text-fg">
                {data.mode || 'paper'} · {data.environment || 'production'}
              </p>
            </div>
          </div>

          {/* API Key */}
          <div className="grid gap-1.5">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-1.5 text-[12.5px] font-medium text-muted">
                <KeyRound className="size-3.5" /> API Key / Token
              </label>
              <button
                type="button"
                onClick={() => {
                  const next = !showKey
                  setShowKey(next)
                  loadCredentials(next || showSecret)
                }}
                className="flex items-center gap-1 text-[11px] text-faint hover:text-fg"
              >
                {showKey ? <EyeOff className="size-3" /> : <Eye className="size-3" />}
                {showKey ? 'Hide' : 'Reveal'}
              </button>
            </div>
            <div className="flex items-center gap-2 rounded-control border border-line bg-surface px-3 py-1.5 font-mono text-[12.5px]">
              <span className="flex-1 truncate select-all">
                {showKey ? rawKey : (rawKey.length > 8 ? `${rawKey.slice(0, 4)}••••••••${rawKey.slice(-4)}` : '••••••••••••')}
              </span>
              <button
                type="button"
                onClick={() => copyToClipboard(rawKey, false)}
                title="Copy API Key"
                className="text-faint hover:text-accent"
              >
                {copiedKey ? <Check className="size-3.5 text-success" /> : <Copy className="size-3.5" />}
              </button>
            </div>
          </div>

          {/* API Secret */}
          <div className="grid gap-1.5">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-1.5 text-[12.5px] font-medium text-muted">
                <ShieldCheck className="size-3.5" /> API Secret
              </label>
              <button
                type="button"
                onClick={() => {
                  const next = !showSecret
                  setShowSecret(next)
                  loadCredentials(next || showKey)
                }}
                className="flex items-center gap-1 text-[11px] text-faint hover:text-fg"
              >
                {showSecret ? <EyeOff className="size-3" /> : <Eye className="size-3" />}
                {showSecret ? 'Hide' : 'Reveal'}
              </button>
            </div>
            <div className="flex items-center gap-2 rounded-control border border-line bg-surface px-3 py-1.5 font-mono text-[12.5px]">
              <span className="flex-1 truncate select-all">
                {showSecret ? rawSecret : (rawSecret.length > 8 ? `${rawSecret.slice(0, 4)}••••••••••••${rawSecret.slice(-4)}` : '••••••••••••')}
              </span>
              <button
                type="button"
                onClick={() => copyToClipboard(rawSecret, true)}
                title="Copy API Secret"
                className="text-faint hover:text-accent"
              >
                {copiedSecret ? <Check className="size-3.5 text-success" /> : <Copy className="size-3.5" />}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </Dialog>
  )
}
