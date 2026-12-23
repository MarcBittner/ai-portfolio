import WDK from '@tetherto/wdk'
import WalletManagerBtc from '@tetherto/wdk-wallet-btc'
import WalletManagerEvm from '@tetherto/wdk-wallet-evm'
import WalletManagerTon from '@tetherto/wdk-wallet-ton'
import WalletManagerTron from '@tetherto/wdk-wallet-tron'

export const CHAINS = {
  ethereum: { label: 'Ethereum (EVM)', module: 'WalletManagerEvm', manager: WalletManagerEvm as unknown, config: '{}', short: 'evm' },
  bitcoin: { label: 'Bitcoin testnet', module: 'WalletManagerBtc', manager: WalletManagerBtc as unknown, config: "{ network: 'testnet', host: '127.0.0.1', port: 1 }", short: 'btc' },
  ton: { label: 'TON', module: 'WalletManagerTon', manager: WalletManagerTon as unknown, config: '{}', short: 'toncoin' },
  tron: { label: 'TRON', module: 'WalletManagerTron', manager: WalletManagerTron as unknown, config: '{}', short: 'trx' },
}
export type Chain = keyof typeof CHAINS

export const DRAFTS = {
  corrected: { label: 'Corrected quickstart', fix: '' },
  placeholder: { label: 'Draft: placeholder seed phrase', fix: 'Show WDK.getRandomSeedPhrase() in the snippet instead of a placeholder string.' },
  chainname: { label: 'Draft: short chain name', fix: 'Use the same name in getAccount as in registerWallet.' },
  noawait: { label: 'Draft: missing await', fix: 'getAccount returns a promise. Add await.' },
  twice: { label: 'Draft: module registered twice', fix: 'Register each chain once, or call dispose before registering it again.' },
}
export type Draft = keyof typeof DRAFTS

export const STEPS = ['Load the SDK', 'Create a seed phrase', 'Register the wallet module', 'Get the first account', 'Read the address', 'Sign and verify a message']

interface Snippet { uses: string[]; makes: string[]; code: string }

export function snippets(chain: Chain, draft: Draft): Snippet[] {
  const c = CHAINS[chain]
  const register = `wdk.registerWallet('${chain}', ${c.module}, ${c.config})`
  return [
    { uses: ['WDK'], makes: [], code: "if (typeof WDK !== 'function') throw new Error('SDK did not load')" },
    { uses: ['WDK'], makes: ['seed'], code: draft === 'placeholder' ? "const seed = 'your seed phrase here'" : 'const seed = WDK.getRandomSeedPhrase()' },
    { uses: ['WDK', 'seed', c.module], makes: ['wdk'], code: [`const wdk = new WDK(seed)`, register, ...(draft === 'twice' ? [register] : [])].join('\n') },
    { uses: ['wdk'], makes: ['account'], code: `const account = ${draft === 'noawait' ? '' : 'await '}wdk.getAccount('${draft === 'chainname' ? c.short : chain}', 0)` },
    { uses: ['account'], makes: ['address'], code: 'const address = await account.getAddress()' },
    { uses: ['account'], makes: ['verified'], code: "const signature = await account.sign('hello')\nconst verified = await account.verify('hello', signature)\nif (!verified) throw new Error('Signature did not verify')" },
  ]
}

export interface StepResult { step: string; code: string; status: 'passed' | 'failed' | 'not run'; output: string }
export interface Run { chain: Chain; draft: Draft; steps: StepResult[]; passed: boolean; failedAt: number | null; fix: string; ms: number }

const AsyncFunction = Object.getPrototypeOf(async () => {}).constructor as new (...args: string[]) => (...a: unknown[]) => Promise<Record<string, unknown>>

export async function run(chain: Chain, draft: Draft): Promise<Run> {
  const started = Date.now()
  const c = CHAINS[chain]
  const scope: Record<string, unknown> = { WDK, [c.module]: c.manager }
  const steps: StepResult[] = []
  let failedAt: number | null = null
  for (const [i, s] of snippets(chain, draft).entries()) {
    if (failedAt !== null) {
      steps.push({ step: STEPS[i], code: s.code, status: 'not run', output: '' })
      continue
    }
    try {
      // Only the constant snippets above are evaluated; chain and draft are allow-listed keys.
      const made = await new AsyncFunction(...s.uses, `${s.code}\nreturn { ${s.makes.join(', ')} }`)(...s.uses.map((n) => scope[n]))
      Object.assign(scope, made)
      const output = made.address ? String(made.address) : made.verified ? 'signature verified' : made.seed ? (WDK.isValidSeed(made.seed as string) ? 'throwaway phrase, not shown' : 'a placeholder, not a seed phrase') : 'ok'
      steps.push({ step: STEPS[i], code: s.code, status: 'passed', output })
    } catch (e) {
      failedAt = i
      steps.push({ step: STEPS[i], code: s.code, status: 'failed', output: (e as Error).message })
    }
  }
  ;(scope.wdk as { dispose?: () => void } | undefined)?.dispose?.()
  return { chain, draft, steps, passed: failedAt === null, failedAt, fix: failedAt === null ? '' : DRAFTS[draft].fix, ms: Date.now() - started }
}

export async function runAll(): Promise<{ draft: Draft; label: string; results: { chain: Chain; failedAt: number | null }[] }[]> {
  const out = []
  for (const draft of Object.keys(DRAFTS) as Draft[]) {
    const results = []
    for (const chain of Object.keys(CHAINS) as Chain[]) results.push({ chain, failedAt: (await run(chain, draft)).failedAt })
    out.push({ draft, label: DRAFTS[draft].label, results })
  }
  return out
}
