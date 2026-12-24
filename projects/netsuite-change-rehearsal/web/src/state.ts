import { useCallback, useEffect, useRef, useState } from 'react'
import { rehearseInWorker, type WorkerLike } from './engine/run'
import type { Input, Report } from './engine/types'
import { sample } from './sample'

const KEY = 'change-rehearsal-1'
export const MAX_TEXT = 400_000

function stored(): Input {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as Input | null
    if (saved && typeof saved.orders === 'string' && Array.isArray(saved.changes) && Array.isArray(saved.production)) return saved
  } catch {
    // A damaged or blocked store only costs the visitor their edits; the sample still works.
  }
  return sample()
}

export const forget = () => {
  try {
    sessionStorage.removeItem(KEY)
  } catch {
    // Nothing was stored.
  }
}

export const makeWorker = () =>
  new Worker(new URL('./engine/rehearse.worker.ts', import.meta.url), { type: 'module' }) as unknown as WorkerLike

export function useRehearsal() {
  const [input, setInput] = useState<Input>(stored)
  const [result, setResult] = useState<{ of: Input; report: Report } | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)

  useEffect(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(input))
    } catch {
      // Storage can be full or switched off; the page works without it.
    }
    setBusy(true)
    let current = true
    const run = rehearseInWorker(input, makeWorker)
    run.result.then(
      (r) => current && (setResult({ of: input, report: r }), setError(''), setBusy(false)),
      (e: Error) => current && (setResult(null), setError(e.message), setBusy(false)),
    )
    return () => {
      current = false
      run.cancel()
    }
  }, [input])

  const reset = useCallback(() => setInput(sample()), [])
  // The last result stays on screen while the next one runs, but never against a different list of changes.
  const ids = (i: Input) => i.changes.map((c) => c.id).join()
  const fits = result && ids(result.of) === ids(input)
  return { input, setInput, report: fits ? result.report : null, rehearsed: fits ? result.of : input, error, busy, reset }
}

export function useHash(): string {
  const read = () => {
    try {
      return decodeURIComponent(location.hash.slice(1))
    } catch {
      return ''
    }
  }
  const [hash, setHash] = useState(read)
  const first = useRef(true)
  useEffect(() => {
    const change = () => setHash(read())
    addEventListener('hashchange', change)
    return () => removeEventListener('hashchange', change)
  }, [])
  useEffect(() => {
    if (!first.current) scrollTo(0, 0)
    first.current = false
  }, [hash])
  return hash
}

export const money = (n: number) =>
  n.toLocaleString('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: Number.isInteger(n) ? 0 : 2 })
export const count = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`
export const listed = (ids: string[]) =>
  ids.length < 2 ? ids.join('') : `${ids.slice(0, -1).join(', ')} and ${ids.at(-1)}`
