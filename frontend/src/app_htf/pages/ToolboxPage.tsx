// @ts-nocheck
import { Activity, Binary, Code2, Cpu, Download, FileCode, FlaskConical, Github, Play, Plus, Rocket, Sparkles, Trash2, Upload, Wrench, Zap } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'

import { BacktestDialog, LaunchWizard } from '../components/forms'
import { Backtests } from './Backtests'
import { ToolboxPanel } from './Toolbox'
import { Badge, Button, Card, ConfirmDialog, Dialog, EmptyState, Field, Input, PageHeader, Select, Skeleton, Textarea, useToast } from '../components/ui'
import {
  deleteCustomStrategy,
  importFromGithub,
  uploadCustomStrategy,
  uploadStrategyFile,
  uploadSubagentFile,
  uploadToolFile,
  useApiMutation,
  useCustomStrategies,
  useStrategies,
  useToolsAndStrategies,
} from '../lib/api'
import { shortDate } from '../lib/format'
import type { Strategy } from '../../shared_htf/types'

export function Toolbox() {
  const { data: toolsData, isLoading } = useToolsAndStrategies()
  const { data: catalogData } = useStrategies()
  const [params, setParams] = useSearchParams()

  // Modal states for uploads
  const [uploadToolOpen, setUploadToolOpen] = useState(false)
  const [uploadStrategyOpen, setUploadStrategyOpen] = useState(false)
  const [uploadSubagentOpen, setUploadSubagentOpen] = useState(false)
  const [githubImportOpen, setGithubImportOpen] = useState(false)

  // Launch and backtest states
  const [launchKey, setLaunchKey] = useState<string | null>(null)
  const [backtestKey, setBacktestKey] = useState<string | null>(null)
  const [customId, setCustomId] = useState<string | null>(null)
  const [backtestOpen, setBacktestOpen] = useState(false)

  const activeTab = params.get('tab') || 'tools'

  const tools = toolsData?.tools ?? []
  const strategies = toolsData?.strategies ?? []

  return (
    <div className="mx-auto max-w-[1240px] p-5 sm:p-8">
      <PageHeader
        title="Bot Hangar Toolbox"
        subtitle="Mathematical algorithms, quantitative anomaly detectors, and trading strategies used by multi-agent bots."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={() => setGithubImportOpen(true)}>
              <Github className="size-4" />
              Import from GitHub
            </Button>
            <Button onClick={() => setUploadToolOpen(true)}>
              <Plus className="size-4" />
              Upload Tool (.py)
            </Button>
            <Button onClick={() => setUploadStrategyOpen(true)}>
              <Upload className="size-4" />
              Upload Strategy
            </Button>
            <Button variant="primary" onClick={() => setUploadSubagentOpen(true)}>
              <Cpu className="size-4" />
              Upload Subagent
            </Button>
          </div>
        }
      />

      {/* Navigation tabs */}
      <div className="mt-6 flex flex-wrap items-center gap-1.5 border-b border-line pb-3" role="tablist">
        <TabButton active={activeTab === 'tools'} onClick={() => setParams({ tab: 'tools' })}>
          <Cpu className="mr-1.5 inline size-3.5" />
          Quant & Math Tools ({tools.length})
        </TabButton>
        <TabButton active={activeTab === 'strategies'} onClick={() => setParams({ tab: 'strategies' })}>
          <FlaskConical className="mr-1.5 inline size-3.5" />
          Strategies Catalog ({strategies.length})
        </TabButton>
        <TabButton active={activeTab === 'plans'} onClick={() => setParams({ tab: 'plans' })}>
          <Wrench className="mr-1.5 inline size-3.5" />
          Execution Playbooks
        </TabButton>
        <TabButton active={activeTab === 'backtests'} onClick={() => setParams({ tab: 'backtests' })}>
          <Play className="mr-1.5 inline size-3.5" />
          Historical Backtests
        </TabButton>
      </div>

      {/* Tab content */}
      <div className="mt-6">
        {activeTab === 'tools' && (
          <QuantToolsSection
            tools={tools}
            isLoading={isLoading}
            onUpload={() => setUploadToolOpen(true)}
            onImportGithub={() => setGithubImportOpen(true)}
          />
        )}

        {activeTab === 'strategies' && (
          <StrategiesSection
            strategies={strategies}
            isLoading={isLoading}
            onLaunch={(key) => setLaunchKey(key)}
            onBacktest={(key) => {
              setBacktestKey(key)
              setBacktestOpen(true)
            }}
            onUpload={() => setUploadStrategyOpen(true)}
          />
        )}

        {activeTab === 'plans' && <ToolboxPanel />}

        {activeTab === 'backtests' && <Backtests embedded />}
      </div>

      {/* Upload Modals */}
      <UploadToolModal open={uploadToolOpen} onClose={() => setUploadToolOpen(false)} />
      <UploadStrategyModal open={uploadStrategyOpen} onClose={() => setUploadStrategyOpen(false)} />
      <UploadSubagentModal open={uploadSubagentOpen} onClose={() => setUploadSubagentOpen(false)} />
      <GithubImportModal open={githubImportOpen} onClose={() => setGithubImportOpen(false)} />

      {/* Launch & Backtest Dialogs */}
      <LaunchWizard open={launchKey !== null} onClose={() => setLaunchKey(null)} strategyKey={launchKey} customId={customId} />
      <BacktestDialog open={backtestOpen} onClose={() => setBacktestOpen(false)} strategyKey={backtestKey} customId={customId} />
    </div>
  )
}

function TabButton({ active, children, onClick }: { active: boolean; children: React.ReactNode; onClick: () => void }) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={`rounded-[7px] px-3.5 py-2 text-[13px] font-medium transition-all ${
        active
          ? 'bg-primary text-primary-foreground shadow-sm'
          : 'text-muted hover:bg-line/40 hover:text-foreground'
      }`}
    >
      {children}
    </button>
  )
}

function QuantToolsSection({
  tools,
  isLoading,
  onUpload,
  onImportGithub,
}: {
  tools: any[]
  isLoading: boolean
  onUpload: () => void
  onImportGithub: () => void
}) {
  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-44 rounded-card" />
        ))}
      </div>
    )
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-[15px] font-semibold text-foreground">Registered Analytical & Math Tools</h2>
          <p className="text-[12.5px] text-muted">Directly accessible by the QUANT agent and dynamic sub-agents for calculations.</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {tools.map((tool) => (
          <Card key={tool.name} className="flex flex-col justify-between p-5 border border-line hover:border-primary/40 transition-colors">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="grid size-8 place-items-center rounded-lg bg-primary/10 text-primary">
                    <Binary className="size-4" />
                  </div>
                  <div>
                    <h3 className="font-mono text-[14px] font-semibold text-foreground">{tool.name}</h3>
                    <span className="text-[11px] text-muted">{tool.category || 'Mathematical / Quant'}</span>
                  </div>
                </div>
                <Badge tone="success">active</Badge>
              </div>

              <p className="mt-3 text-[12.5px] text-muted leading-relaxed">
                {tool.description}
              </p>
            </div>

            <div className="mt-4 pt-3 border-t border-line/60">
              <span className="text-[11px] font-medium uppercase tracking-wider text-faint">Call Signature</span>
              <p className="mt-1 font-mono text-[11px] bg-line/20 p-2 rounded text-foreground overflow-x-auto">
                {tool.signature || 'execute(params) -> dict'}
              </p>
            </div>
          </Card>
        ))}
      </div>

      {tools.length === 0 && (
        <EmptyState
          icon={<Cpu />}
          title="No tools installed"
          description="Upload custom quant algorithms or anomaly detectors to enhance bot accuracy."
          action={
            <Button variant="primary" onClick={onUpload}>
              <Plus /> Upload tool
            </Button>
          }
        />
      )}
    </div>
  )
}

function StrategiesSection({
  strategies,
  isLoading,
  onLaunch,
  onBacktest,
  onUpload,
}: {
  strategies: any[]
  isLoading: boolean
  onLaunch: (key: string) => void
  onBacktest: (key: string) => void
  onUpload: () => void
}) {
  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-52 rounded-card" />
        ))}
      </div>
    )
  }

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-[15px] font-semibold text-foreground">Market Trading Strategies</h2>
          <p className="text-[12.5px] text-muted">Regime-driven execution strategies consulted by the BANKER agent to position capital.</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {strategies.map((strat) => (
          <Card key={strat.name} className="flex flex-col justify-between p-5 border border-line hover:border-primary/40 transition-colors">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="grid size-8 place-items-center rounded-lg bg-amber-500/10 text-amber-500">
                    <FlaskConical className="size-4" />
                  </div>
                  <div>
                    <h3 className="font-mono text-[14px] font-semibold text-foreground">{strat.name}</h3>
                    <span className="text-[11px] text-muted">{strat.category || 'Market Strategy'}</span>
                  </div>
                </div>
                <Badge tone="info">production</Badge>
              </div>

              <p className="mt-3 text-[12.5px] text-muted leading-relaxed">
                {strat.description}
              </p>
            </div>

            <div className="mt-4 pt-3 border-t border-line/60">
              <span className="text-[11px] font-medium uppercase tracking-wider text-faint">Evaluation Contract</span>
              <p className="mt-1 font-mono text-[11px] bg-line/20 p-2 rounded text-foreground overflow-x-auto">
                {strat.signature || 'evaluate(market_data, hypothesis) -> dict'}
              </p>

              <div className="mt-4 flex items-center gap-2">
                <Button size="sm" onClick={() => onBacktest(strat.name)}>
                  <Play className="size-3.5" /> Backtest
                </Button>
                <Button variant="primary" size="sm" onClick={() => onLaunch(strat.name)}>
                  <Rocket className="size-3.5" /> Launch Bot
                </Button>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}

/** MODAL 1: Upload Python Tool (.py) */
function UploadToolModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const toast = useToast()
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)

  async function handleUpload() {
    if (!file) return
    setUploading(true)
    try {
      await uploadToolFile(file)
      toast(`Quant Tool '${file.name}' successfully uploaded and registered in Toolbox!`)
      onClose()
    } catch (err: any) {
      toast(`Upload failed: ${err.message}`, 'error')
    } finally {
      setUploading(false)
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      width={560}
      title="Upload Quant / Analytical Tool (.py)"
      description="Upload a Python script inheriting from BaseTool with an execute(params) method. It immediately becomes available to the QUANT agent."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" loading={uploading} disabled={!file} onClick={handleUpload}>
            Upload & Register Tool
          </Button>
        </>
      }
    >
      <div className="grid gap-4 py-2">
        <Field label="Python Tool File (.py)">
          <Input type="file" accept=".py" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </Field>
        {file && (
          <p className="text-[12px] text-muted">
            Selected: <span className="font-mono font-medium text-foreground">{file.name}</span> ({Math.round(file.size / 1024)} KB)
          </p>
        )}
      </div>
    </Dialog>
  )
}

/** MODAL 2: Upload Strategy (.py or JSON rules) */
function UploadStrategyModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const toast = useToast()
  const [mode, setMode] = useState<'file' | 'json'>('file')
  const [file, setFile] = useState<File | null>(null)
  const [jsonPayload, setJsonPayload] = useState('')
  const [uploading, setUploading] = useState(false)

  async function handleUpload() {
    setUploading(true)
    try {
      if (mode === 'file') {
        if (!file) return
        await uploadStrategyFile(file)
        toast(`Market Strategy '${file.name}' uploaded and active in Toolbox!`)
      } else {
        const parsed = JSON.parse(jsonPayload)
        await uploadCustomStrategy(parsed)
        toast(`JSON Strategy '${parsed.name || "Custom"}' uploaded successfully!`)
      }
      onClose()
    } catch (err: any) {
      toast(`Upload failed: ${err.message}`, 'error')
    } finally {
      setUploading(false)
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      width={600}
      title="Upload Market Trading Strategy"
      description="Upload a Python strategy class (BaseStrategy with evaluate()) or define JSON rule conditions."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            loading={uploading}
            disabled={mode === 'file' ? !file : !jsonPayload.trim()}
            onClick={handleUpload}
          >
            Upload Strategy
          </Button>
        </>
      }
    >
      <div className="grid gap-4 py-2">
        <div className="flex items-center gap-2 border-b border-line pb-3">
          <Button size="sm" variant={mode === 'file' ? 'primary' : 'secondary'} onClick={() => setMode('file')}>
            Python File (.py)
          </Button>
          <Button size="sm" variant={mode === 'json' ? 'primary' : 'secondary'} onClick={() => setMode('json')}>
            JSON Rules DSL
          </Button>
        </div>

        {mode === 'file' ? (
          <Field label="Strategy File (.py)">
            <Input type="file" accept=".py" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </Field>
        ) : (
          <Field label="JSON Strategy Specification">
            <Textarea
              rows={8}
              className="font-mono text-[12px]"
              value={jsonPayload}
              placeholder={`{\n  "name": "Custom Breakout",\n  "entry": [{ "metric": "rsi", "op": "<", "value": 30 }],\n  "exit": [{ "metric": "rsi", "op": ">", "value": 70 }]\n}`}
              onChange={(e) => setJsonPayload(e.target.value)}
            />
          </Field>
        )}
      </div>
    </Dialog>
  )
}

/** MODAL 3: Upload Dynamic Subagent Blueprint */
function UploadSubagentModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const toast = useToast()
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)

  async function handleUpload() {
    if (!file) return
    setUploading(true)
    try {
      const res = await uploadSubagentFile(file)
      toast(`Dynamic Agent blueprint '${file.name}' spawned and loaded into Hangar!`)
      onClose()
    } catch (err: any) {
      toast(`Upload failed: ${err.message}`, 'error')
    } finally {
      setUploading(false)
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      width={560}
      title="Upload Dynamic Subagent Blueprint"
      description="Upload a specialized agent JSON configuration or Python subagent class to be spawned by the Dynamic Agent Factory."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" loading={uploading} disabled={!file} onClick={handleUpload}>
            Spawn Agent
          </Button>
        </>
      }
    >
      <div className="grid gap-4 py-2">
        <Field label="Blueprint File (.json or .py)">
          <Input type="file" accept=".json,.py" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </Field>
      </div>
    </Dialog>
  )
}

/** MODAL 4: GitHub Direct Import */
function GithubImportModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const toast = useToast()
  const [url, setUrl] = useState('')
  const [toolType, setToolType] = useState('tool')
  const [importing, setImporting] = useState(false)

  async function handleImport() {
    if (!url.trim()) return
    setImporting(true)
    try {
      const res = await importFromGithub(url.trim(), toolType)
      toast(`Successfully imported '${res.filename}' from GitHub into the Toolbox!`)
      onClose()
    } catch (err: any) {
      toast(`GitHub import failed: ${err.message}`, 'error')
    } finally {
      setImporting(false)
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      width={580}
      title="Import Tool or Strategy from GitHub"
      description="Provide a direct GitHub file URL or raw URL. The file will be fetched, verified, and hot-loaded into the environment."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" loading={importing} disabled={!url.trim()} onClick={handleImport}>
            Fetch & Hot-Load
          </Button>
        </>
      }
    >
      <div className="grid gap-4 py-2">
        <Field label="GitHub File URL" hint="Supports standard github.com/user/repo/blob/... or raw URLs">
          <Input
            placeholder="https://github.com/user/repo/blob/main/algorithms/volatility_filter.py"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </Field>
        <Field label="Target Type">
          <Select value={toolType} onChange={(e) => setToolType(e.target.value)}>
            <option value="tool">Quant / Math Tool (hangar/toolbox/tools/)</option>
            <option value="strategy">Market Trading Strategy (hangar/toolbox/strategies/)</option>
            <option value="subagent">Dynamic Subagent Blueprint (hangar/agents/)</option>
            <option value="connector">Harvester API Connector (harvester/apis/)</option>
          </Select>
        </Field>
      </div>
    </Dialog>
  )
}
