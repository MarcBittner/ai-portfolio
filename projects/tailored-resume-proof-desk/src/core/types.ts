export type LineKind = 'summary' | 'role' | 'bullet' | 'skills' | 'education'

/** One line of the person's own resume. `job` groups a role heading with the lines under it. */
export interface ResumeLine {
  id: number
  kind: LineKind
  job: string | null
  text: string
}

export type FindingCode = 'nowhere' | 'elsewhere' | 'stretched' | 'moved' | 'direction' | 'role'

/** One claim in a tailored line that the resume does not back. `start` and `end` mark the words. */
export interface Finding {
  code: FindingCode
  words: string
  start: number
  end: number
  message: string
  source?: { id: number; text: string }
}

/** Who wrote the words: copied from the resume, written by the app, or typed by the person. */
export type Origin = 'resume' | 'app' | 'you'

export interface CopyLine {
  id: number
  resumeLineId: number
  text: string
  origin: Origin
  leftOut: boolean
}
export interface CopyLines {
  id: number
  sent: boolean
  lines: CopyLine[]
}

export type Outcome = 'updated' | 'still true' | 'released' | 'asks' | 'sent'
export interface Effect {
  copyId: number
  lineId: number
  outcome: Outcome
  before: string
  /** The new text; for `asks` it is only an offer, and null when the app has none. */
  after: string | null
}
