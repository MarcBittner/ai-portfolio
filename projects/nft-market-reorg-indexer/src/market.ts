import { parseEther } from 'ethers'
import { SimChain, type Tx } from './chain.js'
import type { Db } from './db.js'

export const CONFIRMATIONS = 10
export const ZERO = '0x0000000000000000000000000000000000000000'
const wallet = (n: number) => '0x' + n.toString(16).padStart(2, '0').repeat(20)
export const BUYER = wallet(0xb1)

const CATALOG: [string, string, string][] = [
  ['Ember Fox', 'Night Market', 'rare'], ['Jade Heron', 'Night Market', 'common'], ['Copper Koi', 'Night Market', 'epic'],
  ['Paper Lantern', 'Night Market', 'common'], ['Glass Tiger', 'Night Market', 'legendary'], ['Salt Moth', 'Night Market', 'common'],
  ['Harbor Pass', 'Founders', 'rare'], ['Orchard Pass', 'Founders', 'rare'], ['Summit Pass', 'Founders', 'epic'],
  ['Tide Map', 'Atlas', 'common'], ['Dune Map', 'Atlas', 'common'], ['Aurora Map', 'Atlas', 'legendary'],
]

/** The demo's traffic: it writes to the chain only, never to the indexed tables. */
export class Market {
  chain = new SimChain()
  private listingId = 0
  private open = new Map<number, { token: number; seller: string; price: bigint }>()
  private tick = 0

  async seed(db: Db) {
    this.chain = new SimChain()
    this.listingId = this.tick = 0
    this.open.clear()
    for (const [i, [name, collection, rarity]] of CATALOG.entries()) {
      const token = i + 1
      await db.query('INSERT INTO tokens VALUES ($1,$2,$3,$4,$5)', [token, name, collection, rarity, `ipfs://demo-metadata/${token}.json`])
      const owner = wallet(0x10 + i)
      const txs = [this.chain.tx([{ event: 'Transfer', args: [ZERO, owner, token] }])]
      if (i < 9) txs.push(this.list(token, owner, parseEther((0.05 * (i + 2)).toFixed(2))))
      else if (i === 9) txs.push(this.chain.tx([{ event: 'Staked', args: [token, owner] }]))
      this.chain.mine(txs)
    }
    for (let i = 0; i < CONFIRMATIONS; i++) this.chain.mine([])
    for (const [item, price] of [['Printed Glass Tiger poster', '0.04'], ['Founders hoodie', '0.12']]) {
      await db.query('INSERT INTO orders (item, amount_due) VALUES ($1,$2)', [item, String(parseEther(price!))])
    }
  }

  private list(token: number, seller: string, price: bigint): Tx {
    const id = ++this.listingId
    this.open.set(id, { token, seller, price })
    return this.chain.tx([{ event: 'Listed', args: [id, token, seller, price] }])
  }

  /** Background block: usually one bid. */
  heartbeat() {
    const open = [...this.open]
    const txs: Tx[] = []
    if (open.length && this.tick++ % 2 === 0) {
      const [id, l] = open[this.tick % open.length]!
      txs.push(this.chain.tx([{ event: 'BidPlaced', args: [id, l.token, wallet(0x40 + (this.tick % 8)), (l.price * BigInt(80 + (this.tick % 15))) / 100n] }]))
    }
    this.chain.mine(txs)
  }

  pay(orderId: number, amount: bigint) {
    this.chain.mine([this.chain.tx([{ event: 'OrderPaid', args: [orderId, BUYER, amount] }], true)])
  }

  buy(listingId: number, seller: string, token: number, price: string) {
    this.chain.mine([this.chain.tx([
      { event: 'Sold', args: [listingId, token, BUYER, BigInt(price)] },
      { event: 'Transfer', args: [seller, BUYER, token] },
    ], true)])
    this.open.delete(listingId)
  }

  reorg(depth: number) {
    const out = this.chain.reorg(depth)
    for (const tx of out.dropped) {
      for (const c of tx.calls) {
        if (c.event !== 'Sold') continue
        const [id, token, , price] = c.args as [number, number, string, bigint]
        const seller = tx.calls.find(x => x.event === 'Transfer')!.args[0] as string
        this.open.set(id, { token, seller, price })
      }
    }
    return out
  }
}
