import { decodeEventLog, type Address } from 'viem'
import { KINDS } from '../shared/campaign.js'
import { abi, type Chain } from './chain.js'
import type { Db } from './db.js'

export class Indexer {
  head = 0n
  indexed = 0n
  paused = false
  reorgs = 0
  rolledBack = 0
  errors = 0
  lastError: string | null = null
  private running: Promise<void> | null = null
  private dirty = false

  constructor(private db: Db, private chain: Chain, private pool: Address, private from: bigint) {
    this.indexed = from - 1n
  }

  /** One pass at a time; a call during a pass makes that pass run again. */
  tick(): Promise<void> {
    this.dirty = true
    this.running ??= (async () => {
      try {
        while (this.dirty) {
          this.dirty = false
          await this.pass()
        }
        this.lastError = null
      } catch (e) {
        this.errors += 1
        this.lastError = (e as Error).message.split('\n')[0]!
      } finally {
        this.running = null
      }
    })()
    return this.running
  }

  private async pass() {
    this.head = await this.chain.read.getBlockNumber()
    if (this.paused) return
    await this.unwind()
    for (let n = this.indexed + 1n; n <= this.head; n++) await this.index(n)
  }

  private async hashOnChain(n: bigint): Promise<string | null> {
    if (n > (await this.chain.read.getBlockNumber())) return null
    return (await this.chain.read.getBlock({ blockNumber: n })).hash
  }

  private async unwind() {
    let n = this.indexed
    while (n >= this.from) {
      const { rows } = await this.db.query('SELECT hash FROM blocks WHERE number = $1', [n.toString()])
      if (rows[0]?.hash === (await this.hashOnChain(n))) break
      n -= 1n
    }
    if (n === this.indexed) return
    const gone = await this.db.query('DELETE FROM events WHERE block_number > $1', [n.toString()])
    await this.db.query('DELETE FROM blocks WHERE number > $1', [n.toString()])
    this.reorgs += 1
    this.rolledBack += gone.rowCount ?? 0
    this.indexed = n
  }

  private async index(n: bigint) {
    const block = await this.chain.read.getBlock({ blockNumber: n })
    const logs = await this.chain.read.getLogs({ address: this.pool, blockHash: block.hash })
    const client = await this.db.connect()
    try {
      await client.query('BEGIN')
      for (const log of logs) {
        const { args } = decodeEventLog({ abi, data: log.data, topics: log.topics }) as unknown as {
          args: { wallet: string; kind: number; amount: bigint }
        }
        await client.query(
          `INSERT INTO events (tx_hash, log_index, block_number, wallet, kind, amount)
           VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT (tx_hash, log_index) DO UPDATE SET block_number = EXCLUDED.block_number`,
          [log.transactionHash, log.logIndex, n.toString(), args.wallet.toLowerCase(), KINDS[args.kind], args.amount.toString()],
        )
      }
      await client.query('INSERT INTO blocks (number, hash) VALUES ($1,$2) ON CONFLICT (number) DO UPDATE SET hash = EXCLUDED.hash', [n.toString(), block.hash])
      await client.query('COMMIT')
      this.indexed = n
    } catch (e) {
      await client.query('ROLLBACK')
      throw e
    } finally {
      client.release()
    }
  }
}
