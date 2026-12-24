export interface SourceFile {
  name: string
  text: string
}

export interface Change {
  id: string
  title: string
  asks: string
  worth: number
  /** Orders the requester expects to change; blank means every order. */
  who: string
  /** What must be true of those orders afterwards; blank means the change should not touch orders. */
  then: string
  mayWait: boolean
  files: SourceFile[]
  received: SourceFile[]
  /** Added by the visitor, so their own edits are not edits to a partner's file. */
  own?: boolean
}

export interface Input {
  orders: string
  production: SourceFile[]
  changes: Change[]
  capacity: number
  /** Script files that did not finish; they are reported, not run. */
  hung?: string[]
}

export type Stage = 'enters' | 'approved' | 'warehouse'

export interface AffectedOrder {
  id: string
  source: string
  customer: string
  total: number
  shipdate: string
  stage: Stage
  why: string
  /** False when nobody gets an error message. */
  loud: boolean
}

export type FindingKind =
  | 'stopped'
  | 'loosened'
  | 'missed'
  | 'capacity'
  | 'duties'
  | 'overwritten'
  | 'unreadable'

export interface Finding {
  kind: FindingKind
  text: string
  file: string
  orders: AffectedOrder[]
}

export interface Flow {
  arrived: number
  entered: number
  approved: number
  sent: number
  /** Ship today and would not afterwards, because a request says so. */
  asked: number
  stopped: number
  stoppedValue: number
  /** True when a file in this set could not be judged. */
  uncertain: boolean
}

export interface Correction {
  /** The change whose files are replaced; for an overwrite it is the later one. */
  target: string
  files: SourceFile[]
  changed: string[]
  explains: string[]
}

export interface Verdict {
  id: string
  kind: 'release' | 'hold' | 'wait'
  findings: Finding[]
  needs: string[]
  /** For a wait: the released changes it cannot go live with. */
  clash: string[]
  correction?: Correction
}

export interface Report {
  release: string[]
  releaseWorth: number
  today: Flow
  all: Flow
  advice: Flow
  verdicts: Verdict[]
  problems: string[]
  tried: number
}
