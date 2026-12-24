import { Interface, id, toBeHex } from 'ethers'

export const abi = new Interface([
  'event Transfer(address indexed from, address indexed to, uint256 indexed tokenId)',
  'event Listed(uint256 indexed listingId, uint256 indexed tokenId, address seller, uint256 price)',
  'event BidPlaced(uint256 indexed listingId, uint256 indexed tokenId, address bidder, uint256 amount)',
  'event Sold(uint256 indexed listingId, uint256 indexed tokenId, address buyer, uint256 price)',
  'event Staked(uint256 indexed tokenId, address owner)',
  'event Unstaked(uint256 indexed tokenId, address owner)',
  'event OrderPaid(uint256 indexed orderId, address buyer, uint256 amount)',
])

export interface Log { txHash: string; logIndex: number; topics: string[]; data: string }
export interface Block { number: number; hash: string; parentHash: string; logs: Log[] }
export interface Call { event: string; args: unknown[] }
export interface Tx { hash: string; calls: Call[]; visitor: boolean }

export interface ChainSource {
  head(): number
  block(n: number): Block | undefined
}

/** An in-memory EVM-style chain: real ABI-encoded logs, linked block hashes, and forks. */
export class SimChain implements ChainSource {
  private blocks: (Block & { txs: Tx[] })[] = []
  private nonce = 0
  private fork = 0

  constructor() { this.mine([]) }

  head() { return this.blocks.length - 1 }
  block(n: number) { return this.blocks[n] }

  tx(calls: Call[], visitor = false): Tx {
    return { hash: id(`tx-${++this.nonce}`), calls, visitor }
  }

  mine(txs: Tx[]): Block {
    const number = this.blocks.length
    const parentHash = number ? this.blocks[number - 1]!.hash : toBeHex(0, 32)
    let logIndex = 0
    const logs = txs.flatMap(t => t.calls.map(c => {
      const { topics, data } = abi.encodeEventLog(c.event, c.args)
      return { txHash: t.hash, logIndex: logIndex++, topics, data }
    }))
    const hash = id(`${this.fork}:${number}:${parentHash}:${logs.map(l => l.txHash).join()}`)
    const block = { number, hash, parentHash, logs, txs }
    this.blocks.push(block)
    return block
  }

  /**
   * Replaces the newest `depth` blocks with a branch one block longer.
   * Visitor transactions are left out of the new branch; the rest are mined again.
   */
  reorg(depth: number): { from: number; dropped: Tx[] } {
    const from = Math.max(1, this.blocks.length - depth)
    const orphaned = this.blocks.splice(from)
    this.fork++
    for (const b of orphaned) this.mine(b.txs.filter(t => !t.visitor))
    this.mine([])
    return { from, dropped: orphaned.flatMap(b => b.txs.filter(t => t.visitor)) }
  }
}
