import { readFileSync, writeFileSync } from 'node:fs'
import solc from 'solc'

const input = {
  language: 'Solidity',
  sources: { 'CampaignPool.sol': { content: readFileSync(new URL('../contracts/CampaignPool.sol', import.meta.url), 'utf8') } },
  settings: { optimizer: { enabled: true, runs: 200 }, outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } } },
}
const out = JSON.parse(solc.compile(JSON.stringify(input)))
const errors = (out.errors ?? []).filter((e) => e.severity === 'error')
if (errors.length) throw new Error(errors.map((e) => e.formattedMessage).join('\n'))
const c = out.contracts['CampaignPool.sol'].CampaignPool
writeFileSync(new URL('../src/shared/pool.json', import.meta.url), JSON.stringify({ abi: c.abi, bytecode: `0x${c.evm.bytecode.object}` }))
