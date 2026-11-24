/**
 * KnowledgeBase Client Substitution Store:
 * Replaces client-side IndexedDB with the unified KnowledgeBase backend,
 * while preserving the EXACT SAME export plugpoints and interfaces.
 */

import type { LearnedWeights } from '../core/inference'

const API_BASE = 'http://localhost:8000'

export interface HarvesterConfig {
  proxyBaseUrl: string
  alpaca: { enabled: boolean; wsPath: string; barsPath: string; keyId: string; secretKey: string; feed: string }
  finnhub: { enabled: boolean; newsPath: string; token: string; pollMs: number }
  sec: { enabled: boolean; basePath: string; userAgent: string }
  symbols: string[]
  timeframe: string
  screener: { minConfidence: number; dedupWindowMs: number; dedupThreshold: number }
}

export interface AppStateRecord {
  id: string
  harvester: HarvesterConfig
  weights: Record<string, LearnedWeights>
  bots: any[]
  toolbox: any
  plans: any[]
  bookOverrides: Record<string, string>
}

export interface HistoricBar { symbol: string; tf: string; t: number; o: number; h: number; l: number; c: number; v: number; source: string }
export interface CompanyRecord { ticker: string; ownership: any[]; affiliations: string[]; profile?: any; updatedAt: number }
export interface PinRecord { id: string; ticker: string; title: string; summary: string; source: string; timestamp: number; impactLevel: string; sentiment: number; confidence?: number }

export const defaultHarvesterConfig: HarvesterConfig = {
  proxyBaseUrl: 'http://localhost:8787',
  alpaca: { enabled: true, wsPath: '/proxy/alpaca/stream', barsPath: '/proxy/alpaca/bars', keyId: '', secretKey: '', feed: 'iex' },
  finnhub: { enabled: true, newsPath: '/proxy/finnhub/news', token: '', pollMs: 60000 },
  sec: { enabled: true, basePath: '/proxy/sec', userAgent: 'HTF-Env contact@example.com' },
  symbols: ['AAPL', 'MSFT', 'NVDA'],
  timeframe: '1m',
  screener: { minConfidence: 0.5, dedupWindowMs: 3600000, dedupThreshold: 0.8 },
}

// In-memory fallback cache when server is initializing
let memoryState: AppStateRecord = {
  id: 'main',
  harvester: defaultHarvesterConfig,
  weights: {},
  bots: [],
  toolbox: {},
  plans: [],
  bookOverrides: {}
}
let memoryPins: PinRecord[] = []
let memoryBars: Record<string, HistoricBar[]> = {}

/** 
 * Backward-compatible DB handle getters:
 * Preserved for plugpoint parity with legacy components.
 */
export async function getUserAdminDb() { return null as any }
export async function getStrategyToolDb() { return null as any }
export async function getOsintPinsDb() { return null as any }
export async function getAppDb() { return null as any }
export async function getHistoricDb() { return null as any }
export async function getCompanyDb() { return null as any }

/** 1. App State Plugpoints -> Backed by KnowledgeBase */
export async function loadAppState(): Promise<AppStateRecord> {
  try {
    const res = await fetch(`${API_BASE}/api/knowledgebase/state?state_id=main`)
    if (res.ok) {
      const data = await res.json()
      if (data.state) {
        memoryState = {
          ...memoryState,
          ...data.state,
          harvester: { ...defaultHarvesterConfig, ...(data.state.harvester || {}) },
          bots: Array.isArray(data.state.bots) ? data.state.bots : [],
          plans: Array.isArray(data.state.plans) ? data.state.plans : [],
          bookOverrides: data.state.bookOverrides && typeof data.state.bookOverrides === 'object' ? data.state.bookOverrides : {},
          weights: data.state.weights && typeof data.state.weights === 'object' ? data.state.weights : {},
        }
        return memoryState
      }
    }
  } catch (err) {
    // Offline / fallback to memory cache
  }
  return memoryState
}

export async function saveAppState(state: AppStateRecord): Promise<void> {
  memoryState = state
  try {
    await fetch(`${API_BASE}/api/knowledgebase/state?state_id=main`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ state })
    })
  } catch (err) {
    // Graceful offline degradation
  }
}

/** 2. Historic Bars Plugpoints -> Backed by KnowledgeBase */
export async function saveBars(bars: HistoricBar[]): Promise<void> {
  if (!bars || bars.length === 0) return
  for (const b of bars) {
    const key = `${b.symbol}_${b.tf}`
    if (!memoryBars[key]) memoryBars[key] = []
    memoryBars[key].push(b)
  }
  try {
    await fetch(`${API_BASE}/api/knowledgebase/bars`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ bars })
    })
  } catch (err) {
    // Ignore network error in client loop
  }
}

export async function loadBars(symbol: string, tf: string): Promise<HistoricBar[]> {
  try {
    const res = await fetch(`${API_BASE}/api/knowledgebase/bars?symbol=${encodeURIComponent(symbol)}&tf=${encodeURIComponent(tf)}&limit=500`)
    if (res.ok) {
      const data = await res.json()
      if (Array.isArray(data.bars) && data.bars.length > 0) {
        return data.bars
      }
    }
  } catch (err) {
    // Fallback to memory
  }
  const key = `${symbol}_${tf}`
  return (memoryBars[key] || []).slice().sort((a, b) => a.t - b.t)
}

/** 3. Company Profile Plugpoints -> Backed by KnowledgeBase */
export async function saveCompany(record: CompanyRecord): Promise<void> {
  try {
    await fetch(`${API_BASE}/api/companies/${encodeURIComponent(record.ticker)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ticker: record.ticker,
        name: record.profile?.name || record.ticker,
        sector: record.profile?.sector || 'General',
        ownership: record.ownership || [],
        affiliation: record.affiliations || [],
        authenticity_score: 0.85
      })
    })
  } catch (err) {
    // Ignore offline error
  }
}

export async function loadCompanies(): Promise<CompanyRecord[]> {
  try {
    const res = await fetch(`${API_BASE}/api/companies`)
    if (res.ok) {
      const list = await res.json()
      if (Array.isArray(list)) {
        return list.map(c => ({
          ticker: c.ticker,
          ownership: Array.isArray(c.ownership) ? c.ownership : [],
          affiliations: Array.isArray(c.affiliation) ? c.affiliation : [],
          profile: c,
          updatedAt: Date.now()
        }))
      }
    }
  } catch (err) {
    // Fallback
  }
  return []
}

/** 4. News Pins Plugpoints -> Backed by KnowledgeBase */
export async function savePins(pins: PinRecord[]): Promise<void> {
  memoryPins = pins
  try {
    await fetch(`${API_BASE}/api/knowledgebase/pins/batch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pins })
    })
  } catch (err) {
    // Ignore offline error
  }
}

export async function loadPins(): Promise<PinRecord[]> {
  try {
    const res = await fetch(`${API_BASE}/api/companies/news`)
    if (res.ok) {
      const pins = await res.json()
      if (Array.isArray(pins) && pins.length > 0) {
        return pins.map(p => ({
          id: p.id || `pin-${p.ticker}-${Date.now()}`,
          ticker: p.ticker || 'MARKET',
          title: p.title || '',
          summary: p.content || '',
          source: p.source || 'news',
          timestamp: p.pinned_at ? new Date(p.pinned_at).getTime() : Date.now(),
          impactLevel: p.sentiment_score < -0.3 ? 'HIGH' : 'MEDIUM',
          sentiment: p.sentiment_score || 0,
          confidence: p.authenticity_score || 0.8
        }))
      }
    }
  } catch (err) {
    // Fallback
  }
  return memoryPins
}

/** 5. Strategy Overrides Plugpoints -> Backed by KnowledgeBase App State */
export async function saveStrategyOverrides(regime: string, strategyKey: string): Promise<void> {
  memoryState.bookOverrides[regime] = strategyKey
  await saveAppState(memoryState)
}

export async function loadStrategyOverrides(): Promise<Record<string, string>> {
  const st = await loadAppState()
  return st.bookOverrides || {}
}
