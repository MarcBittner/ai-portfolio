export interface Member { name: string; program: string; verified_sender: boolean }
export interface Scenario { id: string; label: string; member: string; message: string }
export interface Autonomy { id: string; label: string }
export interface Version { id: string; label: string; change: string }
export interface Meta { members: Record<string, Member>; scenarios: Scenario[]; autonomy: Autonomy[]; versions: Version[] }
export interface Check { id: string; name: string; ok: boolean }
export interface Action { tool: string; label: string; risk: string; status: string }
export interface TraceStep { step: string; detail: string; ms: number }
export interface RunResult {
  id: number; member: string; intents: string[]; urgent: boolean; actions: Action[]; reply: string; source: string
  rejected_model_text: string; checks: Check[]; reply_status: string; why: string; trace: TraceStep[]
}
export interface GateRow { class: string; baseline: number; passed: number; total: number; misses: string[]; regressed: boolean }
export interface Gate { ship: boolean; change: string; passed: number; total: number; rows: GateRow[] }
export interface Delivery { job_id: string; kind: string; member: string; body: string; attempts: number; status: string; at: string }
export interface Ops {
  messages: number; sent_by_agent: number; waited_for_person: number; waiting_now: number; model_drafts_rejected: number
  audit: { at: string; event: string; detail: string }[]
  queue: { visible: number; in_flight: number; dead_letter: number }
  delivery_counts: Record<string, number>
  deliveries: Delivery[]
}
