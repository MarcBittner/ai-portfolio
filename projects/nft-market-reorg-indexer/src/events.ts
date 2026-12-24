import { abi, type Log } from './chain.js'

export interface Decoded {
  name: string
  /** The entity this event changes; rollback rebuilds only the keys it touched. */
  key: string
  args: Record<string, string>
}

export function decode(log: Log): Decoded | null {
  const parsed = abi.parseLog({ topics: log.topics, data: log.data })
  if (!parsed) return null
  const args: Record<string, string> = {}
  parsed.fragment.inputs.forEach((input, i) => { args[input.name] = String(parsed.args[i]) })
  const key = parsed.name === 'OrderPaid' ? `order:${args.orderId}` : `token:${args.tokenId}`
  return { name: parsed.name, key, args }
}
