import React, { useEffect, useState } from 'react'
import { apiInspector, SystemDiagnosticReport } from '../lib/api_inspector'
import { AlertTriangle, CheckCircle2, RefreshCw, XCircle, Activity, Server, Radio } from 'lucide-react'

export const ApiDiagnosticBanner: React.FC = () => {
  const [report, setReport] = useState<SystemDiagnosticReport | null>(null)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [isExpanded, setIsExpanded] = useState(false)

  useEffect(() => {
    const unsubscribe = apiInspector.subscribe((newReport) => {
      setReport(newReport)
    })
    apiInspector.startAutoInspection(8000)
    return () => {
      unsubscribe()
      apiInspector.stopAutoInspection()
    }
  }, [])

  const handleManualRefresh = async () => {
    setIsRefreshing(true)
    await apiInspector.runFullDiagnostics()
    setIsRefreshing(false)
  }

  if (!report) {
    return null
  }

  // All endpoints healthy
  if (report.failingCount === 0) {
    return (
      <div className="bg-emerald-950/40 border border-emerald-500/30 text-emerald-300 px-4 py-2 rounded-lg text-xs flex items-center justify-between mb-4 shadow-sm">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
          <span className="font-semibold">FastAPI Connected:</span>
          <span>All {report.totalApis} multi-agent system endpoints are responding normally.</span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-emerald-500 text-[10px]">Active Inspection</span>
          <button
            onClick={handleManualRefresh}
            className="p-1 hover:bg-emerald-900/50 rounded transition-colors"
            title="Probe endpoints now"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-emerald-400 ${isRefreshing ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>
    )
  }

  // Failing endpoints detected
  return (
    <div className="bg-rose-950/60 border border-rose-500/50 text-rose-200 px-4 py-3 rounded-lg text-xs mb-4 shadow-md backdrop-blur-sm">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 animate-pulse" />
          <div>
            <span className="font-bold text-rose-300">
              API Diagnostic Alert: {report.failingCount} of {report.totalApis} endpoints experiencing issues ({report.failureRate}% failure rate)
            </span>
            <div className="text-rose-300/80 text-[11px] mt-0.5">
              {!report.isServerReachable 
                ? 'Cannot connect to Python FastAPI backend. Ensure backend is running on port 8000.'
                : 'Partial backend outage detected. Some multi-agent routes returned HTTP errors.'}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="px-2.5 py-1 bg-rose-900/60 hover:bg-rose-800/80 border border-rose-700/50 rounded text-rose-200 font-medium transition-colors"
          >
            {isExpanded ? 'Hide Diagnostics' : 'Inspect Issues'}
          </button>
          <button
            onClick={handleManualRefresh}
            className="p-1.5 bg-rose-900/60 hover:bg-rose-800/80 border border-rose-700/50 rounded transition-colors"
            title="Re-probe all endpoints"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-rose-300 ${isRefreshing ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {isExpanded && (
        <div className="mt-3 pt-3 border-t border-rose-900/50 space-y-2">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {Object.values(report.results).map((res) => (
              <div
                key={res.endpointId}
                className={`p-2.5 rounded border text-[11px] flex flex-col justify-between ${
                  res.status === 'ok'
                    ? 'bg-emerald-950/20 border-emerald-500/20 text-emerald-300'
                    : 'bg-rose-900/30 border-rose-500/30 text-rose-200'
                }`}
              >
                <div className="flex items-center justify-between font-semibold">
                  <span>{res.name}</span>
                  <span className="flex items-center gap-1">
                    {res.status === 'ok' ? (
                      <span className="text-emerald-400">200 OK ({res.responseTimeMs}ms)</span>
                    ) : (
                      <span className="text-rose-400 font-mono">
                        {res.statusCode ? `HTTP ${res.statusCode}` : 'UNREACHABLE'}
                      </span>
                    )}
                  </span>
                </div>
                <div className="text-[10px] text-zinc-400 font-mono mt-1 flex items-center justify-between">
                  <span>{res.method} {res.endpoint}</span>
                  <span>{res.responseTimeMs}ms</span>
                </div>
                {res.errorDetails && (
                  <div className="mt-1.5 p-1.5 bg-black/40 rounded text-[10px] font-mono text-rose-300 break-words">
                    {res.errorDetails}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div className="text-[11px] text-zinc-400 pt-1 flex justify-between items-center">
            <span>Last checked: {new Date(report.timestamp).toLocaleTimeString()}</span>
            <span>Target: http://127.0.0.1:8000</span>
          </div>
        </div>
      )}
    </div>
  )
}
