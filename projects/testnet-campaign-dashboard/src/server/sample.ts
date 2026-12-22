import type { Address } from 'viem'
import { privateKeyToAccount } from 'viem/accounts'
import type { Chain } from './chain.js'
import type { Db } from './db.js'

const account = (i: number) => privateKeyToAccount(`0x${(i + 1000).toString(16).padStart(64, '0')}`)

/** How far each invented wallet got, so the funnel has a real drop-off to show. */
const DEPTH = [1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 1, 2, 3, 4]

export async function seed(db: Db, chain: Chain, pool: Address, wallets = DEPTH.length) {
  for (let i = 0; i < wallets; i++) {
    const a = account(i)
    const depth = DEPTH[i % DEPTH.length]!
    const size = BigInt(500 + ((i * 1700) % 6000))
    await db.query('INSERT INTO wallets (address, sample) VALUES ($1, true)', [a.address.toLowerCase()])
    await chain.fund(a.address)
    if (depth >= 2) await chain.send(a, pool, 'claim')
    if (depth >= 3) await chain.send(a, pool, 'swap', [size])
    if (depth >= 4) await chain.send(a, pool, i % 2 ? 'stake' : 'supply', [size])
    if (depth >= 5 && !(i % 2)) await chain.send(a, pool, i % 4 ? 'borrow' : 'loop', [i % 4 ? size / 2n : 2n])
    if (depth >= 5 && i % 2) {
      await chain.send(a, pool, 'swap', [1000n])
      await chain.send(a, pool, 'supply', [1000n])
      await chain.send(a, pool, 'borrow', [600n])
    }
  }
}

/** Extra traffic from invented wallets, used to build a backlog while the indexer is stalled. */
export async function burst(db: Db, chain: Chain, pool: Address, start: number, count = 5) {
  for (let i = start; i < start + count; i++) {
    const a = account(10_000 + i)
    await db.query('INSERT INTO wallets (address, sample) VALUES ($1, true) ON CONFLICT DO NOTHING', [a.address.toLowerCase()])
    await chain.fund(a.address)
    await chain.send(a, pool, 'claim')
  }
}
