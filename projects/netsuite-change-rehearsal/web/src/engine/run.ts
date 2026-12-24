import type { Input, Report } from './types'

export type Answer = { started: string } | { report: Report } | { failed: string }

export interface WorkerLike {
  onmessage: ((e: { data: Answer }) => void) | null
  onerror: ((e: { message?: string }) => void) | null
  postMessage(input: Input): void
  terminate(): void
}

/** Runs a rehearsal in a worker, so a partner's script that loops forever can be cut off, named and left out. */
export function rehearseInWorker(input: Input, make: () => WorkerLike, limitMs = 6000): { result: Promise<Report>; cancel: () => void } {
  let cancel = () => undefined as void
  const once = (hung: string[]): Promise<Report> =>
    new Promise((resolve, reject) => {
      const worker = make()
      let running = ''
      const timer = setTimeout(() => {
        worker.terminate()
        if (running && !hung.includes(running)) resolve(once([...hung, running]))
        else reject(new Error('The rehearsal took too long. Try fewer orders or fewer changes.'))
      }, limitMs)
      cancel = () => {
        clearTimeout(timer)
        worker.terminate()
      }
      worker.onmessage = ({ data }) => {
        if ('started' in data) {
          running = data.started
          return
        }
        cancel()
        if ('report' in data) resolve(data.report)
        else reject(new Error(data.failed))
      }
      worker.onerror = (e) => {
        cancel()
        reject(new Error(`The rehearsal could not run: ${e.message || 'the page could not start it'}.`))
      }
      worker.postMessage({ ...input, hung })
    })
  return { result: once([]), cancel: () => cancel() }
}
