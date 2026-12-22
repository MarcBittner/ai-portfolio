export interface Job { stage: string; name: string; status: string; detail: string | null }
export interface Finding {
  id: string; scanner: string; severity: string; title: string; path: string; line: number
  code: string; fixedCode: string; dismissalReason: string | null; onTarget: boolean; blocking: boolean
}
export interface Rule { name: string; passed: boolean; detail: string }
export interface MergeRequest {
  iid: number; title: string; author: string; sourceBranch: string; headSha: string; state: string; mergeable: boolean
  jobs: Job[]; findings: Finding[]; rules: Rule[]; events: { id: string; actor: string; message: string }[]
}
export interface Explanation { text: string; source: string }
