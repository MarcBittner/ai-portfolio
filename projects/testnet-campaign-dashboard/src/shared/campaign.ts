export const KINDS = ['claim', 'swap', 'stake', 'supply', 'borrow', 'loop'] as const
export type Kind = (typeof KINDS)[number]

export const CHAIN_ID = 31337

/** Points per $100 and the most one wallet can earn from each action. */
export const RULES: Record<Kind, { per100: number; flat: number; cap: number }> = {
  claim: { per100: 0, flat: 100, cap: 100 },
  swap: { per100: 1, flat: 0, cap: 100 },
  stake: { per100: 2, flat: 0, cap: 200 },
  supply: { per100: 2, flat: 0, cap: 200 },
  borrow: { per100: 3, flat: 0, cap: 150 },
  loop: { per100: 0, flat: 150, cap: 150 },
}

export type Totals = Partial<Record<Kind, { count: number; amount: number }>>

export function points(totals: Totals): number {
  return KINDS.reduce((sum, k) => {
    const t = totals[k]
    if (!t) return sum
    const r = RULES[k]
    return sum + Math.min(r.cap, r.flat * t.count + Math.floor(t.amount / 100) * r.per100)
  }, 0)
}

export const STEPS = [
  { id: 'signin', label: 'Sign in with a wallet' },
  { id: 'faucet', label: 'Claim test funds' },
  { id: 'swap', label: 'Swap into tTBILL' },
  { id: 'earn', label: 'Stake or lend' },
  { id: 'lever', label: 'Borrow or loop' },
] as const

export function stepsDone(totals: Totals): boolean[] {
  return [true, !!totals.claim, !!totals.swap, !!(totals.stake || totals.supply), !!(totals.borrow || totals.loop)]
}

export const signInMessage = (address: string, nonce: string) =>
  `Sign in to the testnet campaign.\nWallet: ${address}\nNonce: ${nonce}\nThis signature sends no transaction.`
