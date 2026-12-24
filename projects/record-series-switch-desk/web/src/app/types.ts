export type Answering = 'OLD' | 'NEW';

export interface Difference { id: string; cause: string; oldValue: string; newValue: string }
export interface Option { rule: string; value: string; label: string; fixes: number; of: number; breaks: number; allFixes: number; rules: Rules }
export interface Group { cause: string; heading: string; harm: string; total: number; records: Difference[]; options: Option[] }
export interface Rules { text: string; year: string; files: string; codes: Record<string, string> }
export interface Choice { value: string; label: string }
export interface Tab { code: string; name: string; from: number; to: number; ready: boolean; answering: Answering; status: string }

export interface Check {
  ready?: boolean; oldCount: number; newCount: number; same: number; accepted: number; editedSince: number;
  different: number; missing: number; extra: number;
}

export interface Selected {
  code: string; name: string; answering: Answering; ready: boolean; clear: boolean; verdict: string; detail: string; check: Check; groups: Group[];
  rules: Rules; codes: Choice[]; copy: { next?: string; state: string }; waiting: { id: string; edits: number; reason: string }[];
  oldSystemTakesEdits: boolean; decisions: { id: string; decision: string; reason: string }[]; events: { at: string; text: string }[];
  oldAccess: Choice[]; newAccess: Choice[];
}
export interface View { series: Tab[]; selected: Selected }

export interface Answer { id: string; title: string; date: string; access: 'OPEN' | 'PART' | 'CLOSED'; sha256: string }
export interface Lookup { answeredBy: Answering; answer: Answer; rev: number; access: string; oldAnswer: Answer; newAnswer?: Answer; note?: string }

export interface Action {
  type: 'COPY' | 'RULES' | 'HELPFUL_RULES' | 'DECIDE' | 'EDIT' | 'SWITCH' | 'GO_BACK' | 'OLD_SYSTEM';
  series: string; id?: string; rev?: number; change?: { title?: string; date?: string; access?: string };
  rules?: Rules; stopAfter?: number; decision?: string; reason?: string; on?: boolean;
}
export interface Outcome { done: boolean; headline: string; steps: string[] }
export interface ExportVerdict { ready: boolean; verdict: string; check: Check; groups: Group[] }
