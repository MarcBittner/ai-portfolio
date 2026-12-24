import type { Block, ChainSource } from './chain.js'
import { transaction, type Db, type Tx } from './db.js'
import { decode, type Decoded } from './events.js'

export interface Note { at: string; text: string }
type Row = Decoded & { tx_hash: string; log_index: number; block_number: number }

async function project(tx: Tx, e: Row) {
  const a = e.args
  switch (e.name) {
    case 'Transfer':
      await tx.query('INSERT INTO owners VALUES ($1,$2) ON CONFLICT (token_id) DO UPDATE SET owner = $2', [a.tokenId, a.to])
      return
    case 'Listed':
      await tx.query("INSERT INTO listings VALUES ($1,$2,$3,$4,'active')", [a.listingId, a.tokenId, a.seller, a.price])
      return
    case 'BidPlaced':
      await tx.query('INSERT INTO bids VALUES ($1,$2,$3,$4,$5,$6)', [e.tx_hash, e.log_index, a.listingId, a.tokenId, a.bidder, a.amount])
      return
    case 'Sold':
      await tx.query("UPDATE listings SET status = 'sold' WHERE listing_id = $1", [a.listingId])
      return
    case 'Staked':
      await tx.query('INSERT INTO stakes VALUES ($1,$2) ON CONFLICT (token_id) DO UPDATE SET owner = $2', [a.tokenId, a.owner])
      return
    case 'Unstaked':
      await tx.query('DELETE FROM stakes WHERE token_id = $1', [a.tokenId])
      return
    case 'OrderPaid':
      await tx.query('INSERT INTO payments VALUES ($1,$2,$3,$4,$5,$6)', [e.tx_hash, e.log_index, a.orderId, a.buyer, a.amount, e.block_number])
  }
}

export class Indexer {
  paused = false
  indexed = -1
  duplicates = 0
  reorgs = 0
  rolledBack = 0
  notes: Note[] = []

  constructor(private db: Db, private chain: ChainSource, private onChange: () => Promise<unknown> = async () => {}) {}

  note(text: string) {
    this.notes.unshift({ at: new Date().toISOString(), text })
    this.notes.length = Math.min(this.notes.length, 12)
  }

  /** Stores one block and its events in a single transaction. Safe to call again for the same block. */
  async ingest(block: Block): Promise<number> {
    const skipped = await transaction(this.db, async tx => {
      await tx.query(
        'INSERT INTO blocks VALUES ($1,$2,$3) ON CONFLICT (number) DO UPDATE SET hash = $2, parent_hash = $3',
        [block.number, block.hash, block.parentHash])
      let dup = 0
      for (const log of block.logs) {
        const e = decode(log)
        if (!e) continue
        const inserted = await tx.query(
          'INSERT INTO events VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT (tx_hash, log_index) DO NOTHING',
          [log.txHash, log.logIndex, block.number, e.name, e.key, e.args])
        if (!inserted.rowCount) { dup++; continue }
        await project(tx, { ...e, tx_hash: log.txHash, log_index: log.logIndex, block_number: block.number })
      }
      return dup
    })
    this.duplicates += skipped
    return skipped
  }

  /** Newest block both we and the chain agree on. */
  private async commonAncestor(): Promise<number> {
    const { rows } = await this.db.query('SELECT number, hash FROM blocks WHERE number <= $1 ORDER BY number DESC', [this.indexed])
    return rows.find(r => this.chain.block(r.number)?.hash === r.hash)?.number ?? -1
  }

  /** Drops everything above `to`, then rebuilds only the tokens and orders those blocks touched. */
  async rollback(to: number) {
    await transaction(this.db, async tx => {
      const gone = await tx.query('DELETE FROM events WHERE block_number > $1 RETURNING key', [to])
      await tx.query('DELETE FROM blocks WHERE number > $1', [to])
      const keys = [...new Set<string>(gone.rows.map(r => r.key))]
      const ids = (kind: string) => keys.filter(k => k.startsWith(kind)).map(k => Number(k.split(':')[1]))
      const tokens = ids('token:')
      for (const table of ['owners', 'listings', 'bids', 'stakes']) {
        await tx.query(`DELETE FROM ${table} WHERE token_id = ANY($1)`, [tokens])
      }
      await tx.query('DELETE FROM payments WHERE order_id = ANY($1)', [ids('order:')])
      const replay = await tx.query<Row>('SELECT * FROM events WHERE key = ANY($1) ORDER BY block_number, log_index', [keys])
      for (const row of replay.rows) await project(tx, row)
    })
  }

  /** Live following and backfill are the same loop. */
  async sync() {
    if (this.paused) return
    let changed = false
    const ancestor = this.indexed < 0 ? -1 : await this.commonAncestor()
    if (ancestor < this.indexed) {
      const depth = this.indexed - ancestor
      await this.rollback(ancestor)
      this.indexed = ancestor
      this.reorgs++
      this.rolledBack += depth
      this.note(`Reorg: block hashes stopped matching. Rolled back ${depth} blocks to ${ancestor} and replayed the new branch.`)
      changed = true
    }
    const behind = this.chain.head() - this.indexed
    while (this.indexed < this.chain.head()) {
      const block = this.chain.block(this.indexed + 1)!
      await this.ingest(block)
      this.indexed = block.number
      changed = true
    }
    if (behind > 5) this.note(`Backfilled ${behind} blocks up to block ${this.indexed}.`)
    if (changed) await this.onChange()
  }

  reset() {
    this.paused = false
    this.indexed = -1
    this.duplicates = this.reorgs = this.rolledBack = 0
    this.notes = []
  }
}
