import type { ChainSource } from './chain.js'
import type { Db } from './db.js'
import { decode } from './events.js'

/** Recomputes state straight from the chain's logs, without the database, and lists every disagreement. */
export async function audit(db: Db, chain: ChainSource, upTo: number) {
  const want = new Map<string, string>()
  for (let n = 0; n <= upTo; n++) {
    for (const log of chain.block(n)?.logs ?? []) {
      const e = decode(log)
      if (!e) continue
      const a = e.args
      if (e.name === 'Transfer') want.set(`owner of #${a.tokenId}`, a.to!)
      if (e.name === 'Listed') want.set(`listing ${a.listingId}`, 'active')
      if (e.name === 'Sold') want.set(`listing ${a.listingId}`, 'sold')
      if (e.name === 'Staked') want.set(`stake on #${a.tokenId}`, a.owner!)
      if (e.name === 'Unstaked') want.delete(`stake on #${a.tokenId}`)
      if (e.name === 'OrderPaid') want.set(`payment ${log.txHash}`, `order ${a.orderId}: ${a.amount}`)
    }
  }
  const { rows } = await db.query<{ k: string; v: string }>(`
    SELECT 'owner of #' || token_id AS k, owner AS v FROM owners
    UNION ALL SELECT 'listing ' || listing_id, status FROM listings
    UNION ALL SELECT 'stake on #' || token_id, owner FROM stakes
    UNION ALL SELECT 'payment ' || tx_hash, 'order ' || order_id || ': ' || amount FROM payments`)
  const got = new Map(rows.map(r => [r.k, r.v]))
  const differences = [...new Set([...want.keys(), ...got.keys()])]
    .filter(k => want.get(k) !== got.get(k))
    .map(k => ({ record: k, chain: want.get(k) ?? 'absent', database: got.get(k) ?? 'absent' }))
  return { checked: want.size, differences }
}
