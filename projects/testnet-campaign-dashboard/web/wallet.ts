import { createPublicClient, createWalletClient, http, type Address, type Hex } from 'viem'
import { generatePrivateKey, privateKeyToAccount } from 'viem/accounts'
import { foundry } from 'viem/chains'
import pool from '../src/shared/pool.json'

export async function api<T = unknown>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
  const data = await res.json()
  if (!res.ok) throw new Error(data.error ?? res.statusText)
  return data as T
}

const KEY = 'campaign-test-key'

/** A throwaway key kept in this browser, so no wallet extension is needed. */
export function testAccount() {
  let key = localStorage.getItem(KEY) as Hex | null
  if (!key) localStorage.setItem(KEY, (key = generatePrivateKey()))
  return privateKeyToAccount(key)
}

export const savedAddress = (): Address | null => (localStorage.getItem(KEY) ? testAccount().address : null)

export async function signIn() {
  const account = testAccount()
  const { message } = await api<{ message: string }>('/api/nonce', { address: account.address })
  await api('/api/signin', { address: account.address, signature: await account.signMessage({ message }) })
  return account.address
}

export async function sendCall(functionName: string, args: bigint[]) {
  const { pool: address } = await api<{ pool: Address }>('/api/config')
  const transport = http(`${location.origin}/rpc`)
  const read = createPublicClient({ chain: foundry, transport, pollingInterval: 200 })
  const account = testAccount()
  const { request } = await read.simulateContract({ account, address, abi: pool.abi, functionName, args })
  const hash = await createWalletClient({ account, chain: foundry, transport }).writeContract(request)
  await read.waitForTransactionReceipt({ hash })
  return hash
}
