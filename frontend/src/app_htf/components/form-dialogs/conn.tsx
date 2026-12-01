// @ts-nocheck
import { useEffect, useState, type FormEvent } from 'react'

import { createConnection, updateConnection, useApiMutation, useConnections } from '../../lib/api'
import { Button, Dialog, Field, useToast } from '../ui'
import { FieldInput, FieldSelect } from '../form-fields'
import type { Connection } from '../../../shared_htf/types'

type FormState = {
  name: string
  exchange: string
  category: 'stock_data' | 'news' | 'execution'
  apiKey: string
  apiSecret: string
  mode: 'paper' | 'live'
  environment: 'sandbox' | 'production'
}

export function ConnectionForm({ open, onClose, connection = null }: { open: boolean; onClose: () => void; connection?: Connection | null }) {
  const toast = useToast()
  const { data: catalog } = useConnections()
  const editing = connection !== null
  const [form, setForm] = useState<FormState>({ name: '', exchange: 'Alpaca Markets (Equities + WS)', category: 'stock_data', apiKey: '', apiSecret: '', mode: 'paper', environment: 'production' })

  // Create starts blank; edit starts from the stored (masked-only) row — the
  // key/secret fields stay empty and mean "keep the saved credential".
  useEffect(() => {
    if (!open) return
    if (connection) {
      setForm({
        name: connection.name,
        exchange: connection.exchange,
        category: (connection.category as any) ?? 'stock_data',
        apiKey: '',
        apiSecret: '',
        mode: connection.mode,
        environment: connection.environment ?? 'production',
      })
    } else {
      setForm({ name: '', exchange: catalog?.exchanges?.[0] ?? 'Alpaca Markets (Equities + WS)', category: 'stock_data', apiKey: '', apiSecret: '', mode: 'paper', environment: 'production' })
    }
  }, [open, connection, catalog])

  const save = useApiMutation((input: typeof form) => (editing ? updateConnection(connection.id, input) : createConnection(input)), ['connections', 'bots'], {
    onSuccess: () => {
      toast(editing ? 'Connection updated' : 'Connection saved')
      onClose()
    },
  })

  // Credential rotation on edit is optional; the server refuses a half
  // rotation (one field filled) so a stale secret can't survive a new key,
  // and coalesces blank fields to "keep the stored pair".
  function submit(e: FormEvent) {
    e.preventDefault()
    save.mutate(form)
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={editing ? `Edit ${connection.name}` : 'Add exchange connection'}
      description="Credentials are stored per workspace, masked after save, and never returned by the API."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" form="connection-form" loading={save.isPending}>
            {editing ? 'Save changes' : 'Save connection'}
          </Button>
        </>
      }
    >
      <form id="connection-form" onSubmit={submit} className="grid gap-4">
        <div className="grid grid-cols-2 gap-3">
          <Field label="Name">
            <FieldInput required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Alpaca paper account" />
          </Field>
          <Field label="Category" hint="Which feed tab this connection serves">
            <FieldSelect value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value as any })}>
              <option value="stock_data">Stock & Crypto Data</option>
              <option value="news">News & Sentiment</option>
              <option value="execution">Execution / Brokerage</option>
            </FieldSelect>
          </Field>
        </div>
        <Field label="Exchange / Provider">
          <FieldSelect value={form.exchange} onChange={(e) => {
            const val = e.target.value
            let cat: any = form.category
            if (val.includes('News') || val.includes('Finnhub')) cat = 'news'
            else if (val.includes('Alpaca') || val.includes('Broker')) cat = 'execution'
            else cat = 'stock_data'
            setForm({ ...form, exchange: val, category: cat })
          }}>
            {(catalog?.exchanges ?? [
              'Alpaca Markets (Equities + WS)',
              'Polygon.io (Stocks, Options, FX + WS)',
              'Coinbase (Public Crypto WS)',
              'Twelve Data (Global FX + WS)',
              'Fyers (NSE/BSE Data v3)',
              'AngelOne (SmartAPI Market Feed)',
              'Dhan (DhanHQ Real-Time Market Feed)',
              'Finnhub (News, Fundamentals + WS)',
              'OpenCorporates (Global Registry + Officers)',
              'REST API',
              'WebSocket Feed'
            ]).map((exchange) => (
              <option key={exchange} value={exchange}>
                {exchange}
              </option>
            ))}
          </FieldSelect>
        </Field>
        <Field
          label={editing ? 'API key (leave blank to keep the saved key)' : 'API key'}
          hint={editing ? 'Rotating requires the matching API secret — both are replaced together.' : undefined}
        >
          <FieldInput
            required={!editing}
            autoComplete="off"
            value={form.apiKey}
            onChange={(e) => setForm({ ...form, apiKey: e.target.value })}
            placeholder={editing ? connection.keyMasked : undefined}
          />
        </Field>
        <Field
          label={editing ? 'API secret (leave blank to keep the saved secret)' : 'API secret'}
          hint="BSE connections: paste the Upstox access token here. Production tokens rotate daily; sandbox tokens last 30 days."
        >
          <FieldInput
            required={!editing}
            type="password"
            autoComplete="new-password"
            value={form.apiSecret}
            onChange={(e) => setForm({ ...form, apiSecret: e.target.value })}
          />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Default mode" hint="What bots on this account start as.">
            <FieldSelect value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value as 'paper' | 'live' })}>
              <option value="paper">Paper</option>
              <option value="live">Live</option>
            </FieldSelect>
          </Field>
          <Field label="Environment" hint="Sandbox rehearses against the venue's test API; production places real orders.">
            <FieldSelect value={form.environment} onChange={(e) => setForm({ ...form, environment: e.target.value as 'sandbox' | 'production' })}>
              <option value="production">Production</option>
              <option value="sandbox">Sandbox / testnet</option>
            </FieldSelect>
          </Field>
        </div>
        {save.error && <p className="text-[13px] text-danger">{save.error.message}</p>}
      </form>
    </Dialog>
  )
}
