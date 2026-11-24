import { describe, it, expect, vi } from 'vitest'
import { apiInspector, MONITORED_APIS } from './api_inspector'

describe('API Diagnostic Inspector Tests (TDD)', () => {
  it('registers all key multi-agent system endpoints', () => {
    expect(MONITORED_APIS.length).toBeGreaterThanOrEqual(6)
    const endpointIds = MONITORED_APIS.map(e => e.id)
    expect(endpointIds).toContain('health')
    expect(endpointIds).toContain('dashboard')
    expect(endpointIds).toContain('bots')
    expect(endpointIds).toContain('tools')
    expect(endpointIds).toContain('plugins')
    expect(endpointIds).toContain('events')
  })

  it('correctly calculates healthy count and zero failure when all endpoints return 200', async () => {
    // Mock global fetch to return OK for all endpoints
    const originalFetch = global.fetch
    global.fetch = vi.fn().mockImplementation(() =>
      Promise.resolve({
        ok: true,
        status: 200,
        statusText: 'OK',
        text: () => Promise.resolve('{"status": "ok"}'),
        json: () => Promise.resolve({ status: 'ok' }),
        headers: new Headers({ 'content-type': 'application/json' })
      } as any)
    )

    const report = await apiInspector.runFullDiagnostics()
    expect(report.totalApis).toBe(MONITORED_APIS.length)
    expect(report.healthyCount).toBe(MONITORED_APIS.length)
    expect(report.failingCount).toBe(0)
    expect(report.failureRate).toBe(0)
    expect(report.isServerReachable).toBe(true)
    expect(report.criticalIssues.length).toBe(0)

    global.fetch = originalFetch
  })

  it('accurately diagnoses and counts failing endpoints when backend routes fail', async () => {
    const originalFetch = global.fetch
    // Mock fetch so that /api/bots and /api/tools return 500 while others return 200
    global.fetch = vi.fn().mockImplementation((url: string) => {
      if (url.includes('/api/bots') || url.includes('/api/tools')) {
        return Promise.resolve({
          ok: false,
          status: 500,
          statusText: 'Internal Server Error',
          text: () => Promise.resolve('Database connection timeout'),
          json: () => Promise.resolve({ error: 'Database connection timeout' }),
          headers: new Headers({ 'content-type': 'application/json' })
        } as any)
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        statusText: 'OK',
        text: () => Promise.resolve('{"status": "ok"}'),
        json: () => Promise.resolve({ status: 'ok' }),
        headers: new Headers({ 'content-type': 'application/json' })
      } as any)
    })

    const report = await apiInspector.runFullDiagnostics()
    expect(report.failingCount).toBe(2)
    expect(report.healthyCount).toBe(MONITORED_APIS.length - 2)
    expect(report.failureRate).toBeGreaterThan(0)
    expect(report.results['bots'].status).toBe('error')
    expect(report.results['bots'].statusCode).toBe(500)
    expect(report.results['bots'].errorDetails).toContain('HTTP 500: Database connection timeout')
    expect(report.results['tools'].status).toBe('error')
    expect(report.criticalIssues.length).toBe(2)

    global.fetch = originalFetch
  })

  it('handles complete backend offline / network failure gracefully', async () => {
    const originalFetch = global.fetch
    global.fetch = vi.fn().mockImplementation(() =>
      Promise.reject(new Error('Failed to fetch (ECONNREFUSED)'))
    )

    const report = await apiInspector.runFullDiagnostics()
    expect(report.failingCount).toBe(MONITORED_APIS.length)
    expect(report.healthyCount).toBe(0)
    expect(report.failureRate).toBe(100)
    expect(report.isServerReachable).toBe(false)
    expect(report.results['health'].status).toBe('unreachable')
    expect(report.results['health'].errorDetails).toContain('Connection Refused')

    global.fetch = originalFetch
  })
})
