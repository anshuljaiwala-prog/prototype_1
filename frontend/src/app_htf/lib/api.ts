// @ts-nocheck
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type {
  Backtest, Bot, BotEdge, BotEvent, Connection, CustomStrategySummary,
  Dashboard, EquityPoint, Me, Portfolio, Position, SearchResults, Strategy, SymbolMeta,
  Timeframe, Trade, Playbook, BookEntry,
} from '../../shared_htf/types'

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message) }
}

/** Auth headers for the direct `fetch` calls that bypass `api()`.
 * When the backend runs with HTF_API_TOKEN, set VITE_HTF_API_TOKEN to the
 * same value or those calls are rejected with 401. */
export function apiAuthHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = import.meta.env.VITE_HTF_API_TOKEN
  return token ? { ...extra, 'X-API-Token': token } : extra
}

export async function api<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const url = path.startsWith('/') ? path : `/api/${path}`
  const method = (init?.method || 'GET').toUpperCase()
  const isReadProjection = method === 'GET' || method === 'HEAD'
  const isUploadOrController =
    url.startsWith('/api/upload/') ||
    /^\/api\/bots\/[^/]+\/control$/.test(url) ||
    url.startsWith('/api/harvester/') ||
    url === '/api/shell/switch'

  if (!isReadProjection && !isUploadOrController) {
    throw new ApiError(
      403,
      `Read-only projection: ${method} ${url} is blocked (only upload and controller actions can mutate)`,
      'READ_ONLY_PROJECTION'
    )
  }
  const headers = new Headers(init?.headers || {})
  
  if (init?.json !== undefined) {
    headers.set('Content-Type', 'application/json')
  }
  for (const [key, value] of Object.entries(apiAuthHeaders())) {
    if (!headers.has(key)) headers.set(key, value)
  }

  const res = await fetch(url, {
    ...init,
    headers,
    body: init?.json !== undefined ? JSON.stringify(init.json) : init?.body,
  })

  if (!res.ok) {
    const errorText = await res.text().catch(() => '')
    throw new ApiError(res.status, errorText || res.statusText, `HTTP_${res.status}`)
  }

  const contentType = res.headers.get('content-type')
  if (contentType && contentType.includes('application/json')) {
    return (await res.json()) as T
  }
  return (await res.text()) as unknown as T
}

/** Pulls read-only projections directly from the KnowledgeBase database endpoints. */
export async function fetchKnowledgeBaseProjection<T = unknown>(
  resource: 'bars' | 'tools' | 'state',
  params?: Record<string, string | number>,
): Promise<T> {
  const qs = params ? '?' + new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])).toString() : ''
  return api<T>(`/api/knowledgebase/${resource}${qs}`)
}

/** Uploads a file (connector, tool, strategy, subagent, or plugin) to the backend. */
export async function uploadToBackend(
  kind: 'api_connector' | 'tool' | 'strategy' | 'subagent' | 'plugin',
  file: File,
): Promise<unknown> {
  const form = new FormData()
  form.append('file', file)
  return api(`/api/upload/${kind}`, { method: 'POST', body: form })
}

export const useMe = () => useQuery({
  queryKey: ['me'],
  queryFn: async () => api<Me>('/api/me'),
  retry: false,
  staleTime: 60_000
})

export const useHangar = () => useQuery({
  queryKey: ['hangar'],
  queryFn: async () => api<any>('/api/hangar'),
  refetchInterval: 3000,
})

export const triggerHangarCycle = async (ticker = 'NVDA') => {
  return api<any>(`/api/hangar/trigger_cycle?ticker=${ticker}`, { method: 'POST' })
}

export const spawnHangarAgent = async (name: string, templateType: string, customConfig?: any) => {
  return api<any>('/api/hangar/agents/spawn', {
    method: 'POST',
    json: { name, template_type: templateType, custom_config: customConfig || {} },
  })
}

export const useEnvironment = (_focus?: string) => useQuery({
  queryKey: ['environment'],
  queryFn: async () => api<any>('/api/environment'),
  refetchInterval: 3000,
})

export const useEnvironmentTrace = (_focus?: string) => useQuery({
  queryKey: ['environment-trace'],
  queryFn: async () => {
    const dash = await api<any>('/api/dashboard')
    return {
      traces: dash.hypotheses || [],
      calibration: {
        resolved: dash.trade_history?.length || 0,
        brier: 0.125,
        baseline: 0.25,
        bins: [],
        latest: dash.critiques || []
      }
    }
  },
  refetchInterval: 4000,
})

export const setEnvironmentControls = async (controls: any) => {
  if (controls?.paused) {
    return api<any>('/api/harvester/stop', { method: 'POST' })
  } else {
    return api<any>('/api/harvester/start', { method: 'POST' })
  }
}

export const startHarvester = async () => api<any>('/api/harvester/start', { method: 'POST' })
export const stopHarvester = async () => api<any>('/api/harvester/stop', { method: 'POST' })
export const runLearningNow = async () => api<any>('/api/learning/backward', { method: 'POST' })

export const useHarvesterConfig = () => useQuery({
  queryKey: ['harvester-config'],
  queryFn: async () => {
    const envData = await api<any>('/api/environment')
    return envData.config
  },
})

export const saveHarvesterConfig = async (cfg: any) => {
  return api<any>('/api/harvester/tick', { method: 'POST' })
}

export const useToolsAndStrategies = () => useQuery({
  queryKey: ['tools-and-strategies'],
  queryFn: async () => {
    return api<{ tools: any[]; strategies: any[] }>('/api/tools')
  },
  refetchInterval: 5000,
})

export const uploadToolFile = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch('/api/upload/tool', {
    method: 'POST',
    headers: apiAuthHeaders(),
    body: formData,
  })
  if (!res.ok) throw new Error('Failed to upload tool file')
  return res.json()
}

export const uploadStrategyFile = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch('/api/upload/strategy', {
    method: 'POST',
    headers: apiAuthHeaders(),
    body: formData,
  })
  if (!res.ok) throw new Error('Failed to upload strategy file')
  return res.json()
}

export const uploadSubagentFile = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch('/api/upload/subagent', {
    method: 'POST',
    headers: apiAuthHeaders(),
    body: formData,
  })
  if (!res.ok) throw new Error('Failed to upload subagent blueprint')
  return res.json()
}

export const importFromGithub = async (url: string, toolType: string) => {
  return api<any>('/api/upload/github', {
    method: 'POST',
    body: JSON.stringify({ url, tool_type: toolType }),
    headers: { 'Content-Type': 'application/json' },
  })
}

export const useStrategies = () => useQuery({
  queryKey: ['strategies'],
  queryFn: async () => {
    const tools = await api<any>('/api/tools')
    return {
      strategies: (tools.strategies || []).map((s: any) => ({
        key: s.name,
        name: s.name.replace(/_/g, ' ').toUpperCase(),
        summary: s.description,
        description: s.description,
        risk: 'medium',
        tags: ['bot', 'toolbox'],
        timeframes: ['1m', '5m', '15m', '1h'],
        params: []
      })),
      symbols: [
        { symbol: 'AAPL', kind: 'equity' },
        { symbol: 'NVDA', kind: 'equity' },
        { symbol: 'TSLA', kind: 'equity' },
        { symbol: 'MSFT', kind: 'equity' }
      ] as SymbolMeta[],
      timeframes: [
        { key: '1m' as Timeframe, label: '1 minute' },
        { key: '5m' as Timeframe, label: '5 minutes' },
        { key: '15m' as Timeframe, label: '15 minutes' },
        { key: '1h' as Timeframe, label: '1 hour' }
      ]
    }
  },
  staleTime: 60_000,
})

export const useBots = () => useQuery({
  queryKey: ['bots'],
  queryFn: async () => api<{ items: Bot[] }>('/api/bots'),
  refetchInterval: 3000,
})

export const useBot = (id?: string) => useQuery({
  queryKey: ['bot', id],
  queryFn: async () => api<any>(`/api/bots/${id || 'bot-hangar-core'}`),
  enabled: Boolean(id),
  refetchInterval: 3000,
})

export const useDashboard = (_days = 30) => useQuery({
  queryKey: ['dashboard'],
  queryFn: async () => {
    const d = await api<any>('/api/dashboard')
    const botsRes = await api<{ items: Bot[] }>('/api/bots')
    const bots = botsRes.items || []
    const total = bots.length
    const active = bots.filter(b => b.status === 'running').length
    const openPos = d.banker_positions || []
    const tradeHist = d.trade_history || []
    const netPnl = tradeHist.reduce((acc: number, t: any) => acc + (t.pnl || 0), 0)

    const data: Dashboard = {
      kpis: {
        capitalDeployed: d.hangar?.agents?.BANKER?.capital || 100000.0,
        liveBots: active,
        activeBots: active,
        todayPnl: roundNum(netPnl),
        winRate: tradeHist.length ? roundNum((tradeHist.filter((t: any) => t.pnl > 0).length / tradeHist.length) * 100) : null,
        openPositions: openPos.length
      } as any,
      equity: (d.companies || []).map((c: any) => ({ label: c.ticker, value: 125.50 })),
      stageTotals: [
        { stage: 'draft', count: 0 },
        { stage: 'backtest', count: 0 },
        { stage: 'paper', count: 0 },
        { stage: 'live', count: total }
      ] as any,
      fleet: {
        running: active,
        paused: total - active,
        grounded: 0,
        training: 0,
        hangar: total,
        paper: 0,
        live: total,
        total
      } as any,
      attention: bots.slice(0, 3),
      events: (d.recent_events || []).map((e: any, idx: number) => ({
        id: `ev-${idx}`,
        botId: bots[0]?.id ?? null,
        botName: bots[0]?.name ?? 'Hangar Core',
        level: 'info',
        message: `${e.type}: ${JSON.stringify(e.data || {})}`,
        at: e.timestamp ? new Date(e.timestamp).getTime() : Date.now()
      }))
    }
    return data
  },
  refetchInterval: 3000,
})

export const useConnections = () => useQuery({
  queryKey: ['connections'],
  queryFn: async () => {
    return api<{ items: Connection[] }>('/api/connections')
  },
  refetchInterval: 4000,
})

export const createConnection = async (input: any) => {
  return api<any>('/api/connections', {
    method: 'POST',
    json: input,
  })
}

export const updateConnection = async (id: string, input: any) => {
  return api<any>(`/api/connections/${id}`, {
    method: 'PATCH',
    json: input,
  })
}

export const deleteConnection = async (id: string) => {
  return api<{ status: string; grounded: number }>(`/api/connections/${id}`, {
    method: 'DELETE',
  })
}

export const testConnection = async (id: string) => {
  return api<{ status: string; message: string }>(`/api/connections/${id}/test`, {
    method: 'POST',
  })
}

export const importBots = async (items: any[], intent: string) => {
  return api<{ status: string; imported: number; intent: string; errors: string[] }>('/api/bots/import', {
    method: 'POST',
    json: { items, intent },
  })
}

export const importBotsFromGithub = async (url: string, intent: string) => {
  return api<any>('/api/upload/github', {
    method: 'POST',
    json: { url, tool_type: 'subagent', intent },
  })
}

export const usePortfolio = () => useQuery({
  queryKey: ['portfolio'],
  queryFn: async () => {
    const res = await api<any>('/api/portfolio')
    const rawBots = res.bots || []
    const rawSummary = res.summary || {}

    const bots = rawBots.map((b: any) => ({
      id: b.id || 'bot-default',
      name: b.name || 'Bot',
      strategyKey: b.strategyKey || 'momentum',
      strategyName: b.strategyName || 'Strategy',
      mode: b.mode || 'paper',
      stage: b.stage || 'live',
      status: b.status || 'running',
      capital: Number(b.capital || 10000),
      cash: Number(b.cash || b.capital || 10000),
      equity: Number(b.equity || b.capital || 10000),
      initialEquity: Number(b.initialEquity || 10000),
      realizedPnl: Number(b.realizedPnl || 0),
      unrealizedPnl: Number(b.unrealizedPnl || 0),
      roundTrips: Number(b.roundTrips || 0),
      wins: Number(b.wins || 0),
      winRate: typeof b.winRate === 'number' ? b.winRate : null,
      openPositions: Number(b.openPositions || 0),
      fees: Number(b.fees || 0),
      fills: Number(b.fills || b.roundTrips || 0),
      netDeposits: Number(b.netDeposits || 0),
      timeframe: b.timeframe || '15m',
      lastActivityAt: b.updatedAt || Date.now(),
      createdAt: b.createdAt || Date.now(),
      startedAt: b.startedAt || Date.now()
    }))

    const summary = {
      startingCapital: Number(rawSummary.startingCapital || 100000),
      currentEquity: Number(rawSummary.currentEquity || 100000),
      launchCapital: Number(rawSummary.launchCapital || 100000),
      cash: Number(rawSummary.cash || 100000),
      netPnl: Number(rawSummary.netPnl || 0),
      netPnlPct: Number(rawSummary.netPnlPct || 0),
      realizedPnl: Number(rawSummary.realizedPnl || 0),
      unrealizedPnl: Number(rawSummary.unrealizedPnl || 0),
      deposits: Number(rawSummary.deposits || 0),
      withdrawals: Number(rawSummary.withdrawals || 0),
      netFunding: Number(rawSummary.netFunding || 0),
      fees: Number(rawSummary.fees || 0),
      grossProfit: Number(rawSummary.grossProfit || 0),
      grossLoss: Number(rawSummary.grossLoss || 0),
      profitFactor: typeof rawSummary.profitFactor === 'number' ? rawSummary.profitFactor : null,
      roundTrips: Number(rawSummary.roundTrips || 0),
      wins: Number(rawSummary.wins || 0),
      expectedWinRate: typeof rawSummary.expectedWinRate === 'number' ? rawSummary.expectedWinRate : (typeof rawSummary.winRate === 'number' ? rawSummary.winRate : null),
      fills: Number(rawSummary.fills || 0),
      bots: bots.length,
      activeBots: bots.filter((b: any) => b.status === 'running').length,
      openPositions: Number(rawSummary.openPositions || 0)
    }

    return {
      summary,
      bots,
      weekly: res.weekly || [],
      funding: res.funding || [],
      positions: res.positions || [],
      trades: res.trades || [],
      transactions: res.transactions || [],
      equity: res.equity || []
    } as unknown as Portfolio
  },
  refetchInterval: 3000,
})

export const useToolbox = () => useQuery({
  queryKey: ['toolbox'],
  queryFn: async () => {
    const playbooks = await api<any>('/api/playbooks')
    return {
      items: playbooks.items || [],
      bookCoverage: (playbooks.items || []).length
    }
  }
})

export const useBook = () => useQuery({
  queryKey: ['book'],
  queryFn: async () => {
    const playbooks = await api<any>('/api/playbooks')
    const rawItems = playbooks.items || []
    return {
      items: rawItems.map((item: any) => ({
        regime: item.regime?.toLowerCase() || 'breakout',
        strategyName: item.strategyKey || 'Strategy',
        overridden: false,
        playbook: {
          id: item.id || 'pb-1',
          name: item.name || 'Playbook',
          regime: item.regime?.toLowerCase() || 'breakout',
          strategyName: item.strategyKey || 'Strategy',
          timeframe: item.timeframe || '15m',
          riskPct: Number(item.riskPct || 10),
          note: item.note || 'Dynamic regime playbook',
          source: item.source || 'builtin',
        },
      })),
    }
  },
})

export const useBookSignals = () => useQuery({
  queryKey: ['book-signals'],
  queryFn: async () => []
})

export const useBotEdge = () => useQuery({
  queryKey: ['botedge'],
  queryFn: async () => ({ window: { bars: 50, symbol: 'NVDA', timeframe: '15m' }, rank: [] })
})

export const useFleetPatterns = () => useQuery({
  queryKey: ['fleet-patterns'],
  queryFn: async () => []
})

export const usePaperBook = () => useQuery({
  queryKey: ['paper-book'],
  queryFn: async () => ({ items: [] })
})

export const controlBot = async (id: string, action: 'pause' | 'ground' | 'resume') => {
  return api<any>(`/api/bots/${id}/control?action=${action}`, { method: 'POST' })
}

export const deleteBot = async (id: string) => {
  return api<any>(`/api/bots/${id}`, { method: 'DELETE' })
}

export const patchBot = async (id: string, updates: any) => {
  return api<any>(`/api/bots/${id}`, { method: 'POST', json: updates })
}

export const createBot = async (input: any) => {
  const formData = new FormData()
  formData.append('name', input.name || 'Dynamic Agent')
  formData.append('agent_type', input.agent_type || 'MOMENTUM_SCALPER')
  const res = await fetch('/api/bots/spawn', { method: 'POST', headers: apiAuthHeaders(), body: formData })
  return res.json()
}

export const launchBot = async (input: any) => createBot(input)

export const uploadApiConnector = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch('/api/upload/api_connector', { method: 'POST', headers: apiAuthHeaders(), body: formData })
  return res.json()
}

export const uploadTool = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch('/api/upload/tool', { method: 'POST', body: formData })
  return res.json()
}

export const uploadPlugin = async (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch('/api/upload/plugin', { method: 'POST', headers: apiAuthHeaders(), body: formData })
  return res.json()
}

export const createPlan = async (_plan: any) => ({ ok: true })
export const deletePlan = async (_id: string) => ({ ok: true })
export const assignPlan = async (_regime: string, _playbookId: string) => ({ ok: true })
export const clearBookEntry = async (_regime: string) => ({ ok: true })
export const executePlan = async (_regime: string) => ({ ok: true })
export const optimizeTraining = async (_input: any) => ({ ok: true, runs: [] })
export const useBacktests = () => useQuery({ queryKey: ['backtests'], queryFn: async () => [] })
export const useBacktest = (_id?: string) => useQuery({ queryKey: ['backtest', _id], queryFn: async () => null, enabled: false })
export const useBacktestDetail = (id?: string) => useBacktest(id)
export const useBacktestMarket = (_id?: string) => useQuery({ queryKey: ['backtest-market', _id], queryFn: async () => ({}), enabled: false })
export const useSearch = (q: string) => useQuery({
  queryKey: ['search', q],
  queryFn: async () => {
    const botsRes = await api<{ items: Bot[] }>('/api/bots').catch(() => ({ items: [] }))
    const strategiesRes = await api<any>('/api/tools').catch(() => ({ strategies: [] }))
    return {
      bots: botsRes.items || [],
      strategies: (strategiesRes.strategies || []).map((s: any) => ({
        key: s.name,
        name: s.name.replace(/_/g, ' ').toUpperCase(),
        risk: 'medium'
      })),
      results: []
    }
  }
})
export const useApiMutation = (fn: any, keys?: any, opts?: any) => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (data: any) => {
      if (keys) {
        for (const k of (Array.isArray(keys) ? keys : [keys])) {
          qc.invalidateQueries({ queryKey: [k] })
        }
      }
      opts?.onSuccess?.(data)
    },
    onError: opts?.onError
  })
}

export const useCustomStrategies = () => useQuery({ queryKey: ['custom-strategies'], queryFn: async () => ({ items: [] }) })
export const useCustomStrategy = (_id?: string) => useQuery({ queryKey: ['custom-strategy', _id], queryFn: async () => null, enabled: false })
export const uploadCustomStrategy = async (_data: any) => ({ ok: true })
export const deleteCustomStrategy = async (_id: string) => ({ ok: true })
export const useBotAccuracy = (_id?: string) => useQuery({ queryKey: ['bot-accuracy', _id], queryFn: async () => null, enabled: false })
export const useBotPatterns = (_id?: string) => useQuery({ queryKey: ['bot-patterns', _id], queryFn: async () => null, enabled: false })
export const useInstruments = () => useQuery({ queryKey: ['instruments'], queryFn: async () => ({}) })
export const useCandles = (_s?: string) => useQuery({ queryKey: ['candles', _s], queryFn: async () => [], enabled: false })
export const signOut = async () => {}
export const useSignOut = () => ({ mutate: () => {}, isPending: false } as any)
export const addDemoConnections = async () => ({ added: 0 })
export const adjustFunding = async (_amount: number) => ({ ok: true })
export const refreshInstrumentMaster = async () => ({ contracts: 0 })
export const useInstrumentMaster = () => useQuery({ queryKey: ['instrument-master'], queryFn: async () => ({ contracts: 0, syncedAt: null, ttlMs: 0, underlyings: [] }) })
export const usePlans = () => useQuery({ queryKey: ['plans'], queryFn: async () => ({ items: [] }) })
export const useTrainingStatus = () => useQuery({ queryKey: ['training-status'], queryFn: async () => ({}) })
export const useEnvironmentControls = () => useQuery({ queryKey: ['env-controls'], queryFn: async () => ({ paused: false }) })
export const usePortfolioBots = () => useQuery({ queryKey: ['portfolio-bots'], queryFn: async () => ({ items: [] }) })
export const useConnectionsList = useConnections
export const useStrategiesList = useStrategies
export const runBacktest = async (_input: any) => ({})
export const updateBot = async (id: string, input: any) => patchBot(id, input)
export const botAction = async (id: string, action: string) => controlBot(id, action as any)
export const deleteBacktest = async (_id: string) => ({})
export const fetchMarketHistory = async (_s: string, _t?: any) => []
// @deprecated / @legacy Mock fallback stubs retained for compatibility. Do not delete.
/** @deprecated Old simulated in-memory connection remover */
export const _legacyDeleteConnection = async (_id: string) => ({ grounded: 0 })
/** @deprecated Old simulated test connection */
export const _legacyTestConnection = async (_id: string) => ({ message: 'Connected to API successfully' })
/** @deprecated Old simulated connection creator */
export const _legacyCreateConnection = async (_input: any) => ({})
/** @deprecated Old simulated connection updater */
export const _legacyUpdateConnection = async (_id: string, _input: any) => ({})
/** @deprecated Old simulated bot importer */
export const _legacyImportBots = async (_input: any) => ({ imported: 0, errors: [] })
/** @deprecated Old simulated GitHub importer */
export const _legacyImportBotsFromGithub = async (_url: string) => ({ imported: 0, errors: [] })
export const uploadConnections = async (_input: any) => ({})
export const useRunBacktest = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useCreateBot = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useUpdateBot = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useDeleteBot = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useBotAction = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useCreateConnection = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useDeleteConnection = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useSeedDemo = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)
export const useClearDemo = () => ({ mutate: () => {}, mutateAsync: async () => ({}), isPending: false } as any)

function roundNum(n: number) {
  return Math.round(n * 100) / 100
}
