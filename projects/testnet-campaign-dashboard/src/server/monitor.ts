import type { Indexer } from './indexer.js'

export const LAG_LIMIT = 2n

export type Alert = { name: string; detail: string; firedAt: string; resolvedAt: string | null }

export class Monitor {
  alerts: Alert[] = []

  constructor(private indexer: Indexer, private now = () => new Date()) {}

  check() {
    const lag = this.indexer.head - this.indexer.indexed
    this.set('IndexerLag', lag > LAG_LIMIT, `indexer is ${lag} blocks behind the chain (limit ${LAG_LIMIT})`)
    this.set('IndexerError', !!this.indexer.lastError, this.indexer.lastError ?? '')
  }

  private set(name: string, firing: boolean, detail: string) {
    const open = this.alerts.find((a) => a.name === name && !a.resolvedAt)
    if (firing && !open) this.alerts.unshift({ name, detail, firedAt: this.now().toISOString(), resolvedAt: null })
    else if (firing && open) open.detail = detail
    else if (!firing && open) open.resolvedAt = this.now().toISOString()
    this.alerts.length = Math.min(this.alerts.length, 10)
  }

  metrics(): string {
    const i = this.indexer
    const rows: [string, string, bigint | number][] = [
      ['chain_head_block', 'gauge', i.head],
      ['indexer_block', 'gauge', i.indexed],
      ['indexer_lag_blocks', 'gauge', i.head - i.indexed],
      ['indexer_reorgs_total', 'counter', i.reorgs],
      ['indexer_events_rolled_back_total', 'counter', i.rolledBack],
      ['indexer_errors_total', 'counter', i.errors],
      ['alerts_firing', 'gauge', this.alerts.filter((a) => !a.resolvedAt).length],
    ]
    return rows.map(([n, t, v]) => `# TYPE ${n} ${t}\n${n} ${v}`).join('\n') + '\n'
  }
}
