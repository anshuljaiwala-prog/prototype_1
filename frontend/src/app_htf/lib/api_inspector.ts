/**
 * API Diagnostic Inspector
 * Actively tests, tracks, and diagnoses all FastAPI endpoints.
 * Measures response times, error codes, network connectivity, and reports 
 * exactly how many APIs are experiencing issues and what causes them.
 */

export interface ApiEndpointSpec {
  id: string
  name: string
  endpoint: string
  method: 'GET' | 'POST'
  payload?: any
  category: 'core' | 'hangar' | 'telemetry' | 'plugins'
}

export interface ApiDiagnosticResult {
  endpointId: string
  name: string
  endpoint: string
  method: 'GET' | 'POST'
  status: 'ok' | 'error' | 'unreachable'
  statusCode?: number
  responseTimeMs: number
  errorDetails?: string
  lastChecked: number
}

export interface SystemDiagnosticReport {
  timestamp: number
  totalApis: number
  healthyCount: number
  failingCount: number
  isServerReachable: boolean
  failureRate: number
  results: Record<string, ApiDiagnosticResult>
  criticalIssues: string[]
}

export const MONITORED_APIS: ApiEndpointSpec[] = [
  { id: 'health', name: 'System Health Check', endpoint: '/api/health', method: 'GET', category: 'core' },
  { id: 'dashboard', name: 'Real-time Dashboard Summary', endpoint: '/api/dashboard', method: 'GET', category: 'core' },
  { id: 'bots', name: 'Bot Hangar Status & Positions', endpoint: '/api/bots', method: 'GET', category: 'hangar' },
  { id: 'tools', name: 'Toolbox Tools & Strategies', endpoint: '/api/tools', method: 'GET', category: 'hangar' },
  { id: 'plugins', name: 'Environment Plugins', endpoint: '/api/plugins', method: 'GET', category: 'plugins' },
  { id: 'events', name: 'Event Bus Stream History', endpoint: '/api/events', method: 'GET', category: 'telemetry' },
  { id: 'shells', name: 'Pluggable Shells Listing', endpoint: '/api/shells', method: 'GET', category: 'core' },
]

class ApiInspector {
  private lastReport: SystemDiagnosticReport | null = null
  private listeners = new Set<(report: SystemDiagnosticReport) => void>()
  private pollingInterval: any = null

  public subscribe(listener: (report: SystemDiagnosticReport) => void) {
    this.listeners.add(listener)
    if (this.lastReport) {
      listener(this.lastReport)
    }
    return () => {
      this.listeners.delete(listener)
    }
  }

  private notify() {
    if (this.lastReport) {
      for (const listener of this.listeners) {
        try {
          listener(this.lastReport)
        } catch (err) {
          console.error('[ApiInspector] Listener notification error:', err)
        }
      }
    }
  }

  public async probeEndpoint(spec: ApiEndpointSpec): Promise<ApiDiagnosticResult> {
    const startTime = performance.now()
    const result: ApiDiagnosticResult = {
      endpointId: spec.id,
      name: spec.name,
      endpoint: spec.endpoint,
      method: spec.method,
      status: 'error',
      responseTimeMs: 0,
      lastChecked: Date.now()
    }

    try {
      const controller = new AbortController()
      const timeoutId = setTimeout(() => controller.abort(), 6000)

      const response = await fetch(spec.endpoint, {
        method: spec.method,
        headers: {
          'Accept': 'application/json',
          'Content-Type': 'application/json'
        },
        signal: controller.signal,
        body: spec.payload ? JSON.stringify(spec.payload) : undefined
      })

      clearTimeout(timeoutId)
      result.responseTimeMs = Math.round(performance.now() - startTime)
      result.statusCode = response.status

      if (response.ok) {
        result.status = 'ok'
      } else {
        result.status = 'error'
        const errorText = await response.text().catch(() => '')
        result.errorDetails = `HTTP ${response.status}: ${errorText || response.statusText}`
      }
    } catch (err: any) {
      result.responseTimeMs = Math.round(performance.now() - startTime)
      result.status = 'unreachable'
      if (err.name === 'AbortError') {
        result.errorDetails = 'Request timed out after 6000ms. FastAPI backend is not responding in time.'
      } else {
        result.errorDetails = `Network Failure / Connection Refused: ${err.message || 'FastAPI backend appears offline on port 8000.'}`
      }
    }

    return result
  }

  public async runFullDiagnostics(): Promise<SystemDiagnosticReport> {
    const results: Record<string, ApiDiagnosticResult> = {}
    const criticalIssues: string[] = []
    let healthyCount = 0
    let failingCount = 0

    // Probe all endpoints in parallel
    const probes = await Promise.all(MONITORED_APIS.map(spec => this.probeEndpoint(spec)))

    let isServerReachable = false

    for (const probe of probes) {
      results[probe.endpointId] = probe
      if (probe.status === 'ok') {
        healthyCount++
        isServerReachable = true
      } else {
        failingCount++
        criticalIssues.push(`[${probe.name}] ${probe.endpoint} failed: ${probe.errorDetails}`)
      }
    }

    const totalApis = MONITORED_APIS.length
    const failureRate = totalApis > 0 ? (failingCount / totalApis) * 100 : 0

    this.lastReport = {
      timestamp: Date.now(),
      totalApis,
      healthyCount,
      failingCount,
      isServerReachable,
      failureRate: Math.round(failureRate),
      results,
      criticalIssues
    }

    this.notify()
    return this.lastReport
  }

  public startAutoInspection(intervalMs: number = 10000) {
    if (this.pollingInterval) clearInterval(this.pollingInterval)
    this.runFullDiagnostics()
    this.pollingInterval = setInterval(() => {
      this.runFullDiagnostics()
    }, intervalMs)
  }

  public stopAutoInspection() {
    if (this.pollingInterval) {
      clearInterval(this.pollingInterval)
      this.pollingInterval = null
    }
  }

  public getLatestReport(): SystemDiagnosticReport | null {
    return this.lastReport
  }
}

export const apiInspector = new ApiInspector()
