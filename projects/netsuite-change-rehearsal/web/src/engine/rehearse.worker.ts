import { rehearse } from './rehearse'
import { message, watch } from './script'
import type { Answer } from './run'
import type { Input } from './types'

const answer = (a: Answer) => (postMessage as (a: Answer) => void)(a)
let last = ''
watch.started = (file) => {
  if (file !== last) answer({ started: (last = file) })
}

self.onmessage = (e: MessageEvent<Input>) => {
  try {
    answer({ report: rehearse(e.data) })
  } catch (error) {
    answer({ failed: `The rehearsal stopped: ${message(error)}` })
  }
}
