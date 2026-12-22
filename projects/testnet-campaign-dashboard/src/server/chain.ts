import { spawn, type ChildProcess } from 'node:child_process'
import { createPublicClient, createTestClient, createWalletClient, http, parseEther, publicActions, type Address, type Hex } from 'viem'
import { privateKeyToAccount, type PrivateKeyAccount } from 'viem/accounts'
import { foundry } from 'viem/chains'
import pool from '../shared/pool.json' with { type: 'json' }

export const abi = pool.abi

export async function startAnvil(port: number): Promise<{ url: string; proc: ChildProcess }> {
  const proc = spawn(
    process.env.ANVIL_BIN ?? 'anvil',
    ['--host', '127.0.0.1', '--port', String(port), '--accounts', '1', '--prune-history', '64', '--transaction-block-keeper', '2000'],
    { stdio: ['ignore', 'pipe', 'inherit'] },
  )
  await new Promise<void>((resolve, reject) => {
    proc.once('error', reject)
    proc.once('exit', (code) => reject(new Error(`anvil exited with ${code}`)))
    proc.stdout!.on('data', (d: Buffer) => d.includes('Listening on') && resolve())
  })
  // Drain stdout or the pipe fills and the node stops answering.
  proc.stdout!.removeAllListeners('data').resume()
  return { url: `http://127.0.0.1:${port}`, proc }
}

export function connect(url: string) {
  const transport = http(url)
  const read = createPublicClient({ chain: foundry, transport, pollingInterval: 50, cacheTime: 0 })
  const test = createTestClient({ chain: foundry, mode: 'anvil', transport }).extend(publicActions)
  const writer = (account: PrivateKeyAccount) => createWalletClient({ account, chain: foundry, transport })
  const fund = (address: Address) => test.setBalance({ address, value: parseEther('1') })

  async function send(account: PrivateKeyAccount, to: Address, functionName: string, args: readonly unknown[] = []) {
    const hash = await writer(account).writeContract({ address: to, abi, functionName, args })
    const receipt = await read.waitForTransactionReceipt({ hash })
    if (receipt.status !== 'success') throw new Error(`${functionName} reverted`)
    return hash
  }

  async function deploy(): Promise<Address> {
    const account = privateKeyToAccount(`0x${'11'.repeat(32)}`)
    await fund(account.address)
    const hash = await writer(account).deployContract({ abi, bytecode: pool.bytecode as Hex })
    const receipt = await read.waitForTransactionReceipt({ hash })
    return receipt.contractAddress!
  }

  return { url, read, test, fund, send, deploy }
}

export type Chain = ReturnType<typeof connect>
