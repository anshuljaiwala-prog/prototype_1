// @ts-nocheck
import { Bot as BotIcon, Plus, Upload } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'

import { EdgePanel } from './Edge'
import { StrategyBookPanel } from './Book'
import { BotImportDialog } from '../components/forms'
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton } from '../components/ui'
import { useBots } from '../lib/api'
import { money } from '../lib/format'
import { BOT_STAGES, type Bot } from '../../shared_htf/types'

const BOTS_TABS = [
  { key: 'deployed', label: 'Deployed Bots' },
  { key: 'edge', label: 'Edge Ranking' },
  { key: 'book', label: 'Strategy Book' },
]

export function Bots() {
  const { data: botsData, isLoading: botsLoading } = useBots()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [importing, setImporting] = useState(false)

  const tab = params.get('tab') || 'deployed'
  const items = useMemo(() => botsData?.items ?? [], [botsData])

  return (
    <div className="mx-auto max-w-[1240px] p-5 sm:p-8 space-y-6">
      <PageHeader
        title="Deployed Bots"
        subtitle={`${items.length} deployed bot${items.length === 1 ? '' : 's'} operating across market regimes.`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={() => setImporting(true)}>
              <Upload className="size-4" />
              Import Bots
            </Button>
            <Button variant="primary" onClick={() => navigate('/toolbox')}>
              <Plus className="size-4" />
              New Bot
            </Button>
          </div>
        }
      />

      {/* Tabs: Deployed Bots, Edge Ranking, Strategy Book */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-line pb-3" role="tablist">
        {BOTS_TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            aria-selected={tab === t.key}
            onClick={() => setParams(t.key === 'deployed' ? {} : { tab: t.key })}
            className={`rounded-[7px] px-3.5 py-2 text-[13px] font-medium transition-all ${
              tab === t.key
                ? 'bg-primary text-primary-foreground shadow-sm'
                : 'text-muted hover:bg-line/40 hover:text-foreground'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab Panels */}
      {tab === 'deployed' && (
        <DeployedBotsView
          items={items}
          isLoading={botsLoading}
          onNavigate={(id) => navigate(`/bots/${id}`)}
          onLaunch={() => navigate('/toolbox')}
        />
      )}

      {tab === 'edge' && <EdgePanel />}
      {tab === 'book' && <StrategyBookPanel />}

      {/* Dialogs */}
      <BotImportDialog open={importing} onClose={() => setImporting(false)} />
    </div>
  )
}

/** Pure Deployed Bots View */
function DeployedBotsView({
  items,
  isLoading,
  onNavigate,
  onLaunch,
}: {
  items: Bot[]
  isLoading: boolean
  onNavigate: (id: string) => void
  onLaunch: () => void
}) {
  if (isLoading) {
    return (
      <div className="overflow-hidden rounded-card border border-line p-4 space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-12 rounded-lg" />
        ))}
      </div>
    )
  }

  if (items.length === 0) {
    return (
      <EmptyState
        icon={<BotIcon />}
        title="No deployed bots"
        description="Pick a strategy from the toolbox to launch your first bot into paper or live trading."
        action={
          <Button variant="primary" onClick={onLaunch}>
            <Plus className="size-4" /> Launch Bot
          </Button>
        }
      />
    )
  }

  return (
    <div className="overflow-hidden rounded-card border border-line">
      <table className="w-full table-fixed text-left text-[13.5px]">
        <thead>
          <tr className="h-10 border-b border-line bg-surface/50 text-[12px] text-muted">
            <th scope="col" className="w-[30%] px-4 font-medium">Bot</th>
            <th scope="col" className="w-[20%] px-4 font-medium">Symbols</th>
            <th scope="col" className="w-[15%] px-4 font-medium">Stage</th>
            <th scope="col" className="w-[15%] px-4 font-medium">Status</th>
            <th scope="col" className="w-[20%] px-4 text-right font-medium">Equity / Capital</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {items.map((bot) => (
            <tr
              key={bot.id}
              onClick={() => onNavigate(bot.id)}
              className="h-13 cursor-pointer transition-colors hover:bg-surface/80"
            >
              <td className="truncate px-4">
                <span className="flex items-center gap-2.5">
                  <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-surface-2 text-muted">
                    <BotIcon className="size-3.5" />
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate font-medium text-foreground">{bot.name}</span>
                    <span className="block truncate text-[11px] text-muted">{bot.strategyName}</span>
                  </span>
                </span>
              </td>
              <td className="truncate px-4 text-muted font-mono text-[12px]">
                {(bot.symbols || []).join(', ')}
              </td>
              <td className="px-4">
                <Badge tone={bot.stage === 'live' ? 'success' : 'info'}>
                  {BOT_STAGES.find((s) => s.key === bot.stage)?.label ?? bot.stage}
                </Badge>
              </td>
              <td className="px-4">
                <Badge tone={bot.status === 'running' ? 'success' : 'warning'} dot>
                  {bot.status}
                </Badge>
              </td>
              <td className="px-4 text-right font-mono font-medium text-foreground">
                {money(bot.equity || bot.capital || 100000)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
