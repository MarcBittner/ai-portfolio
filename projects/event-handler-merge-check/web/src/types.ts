export interface Input { source: string; schema: string; events: string }
export interface Row { id: string; name: string; tried: number; wrong: number; example: string | null; trial: string | null }
export interface Report { merge: boolean; tried: number; wrong: number; rows: Row[]; notes: string[]; notRun: number[] }
export interface Step { consumer: string; event: string; attempt: number; line: number; what: string; result: string; mark: string; saved: string[] }
export interface Replay { trial: string; name: string; how: string; steps: Step[]; says: string[] }
export interface Line { mark: string; text: string }
export interface Offer {
  by: "model" | "rule" | "none"; title: string | null; why: string | null; source: string | null; schema: string | null;
  diff: Line[] | null; tables: Line[] | null; before: Report; after: Report | null; note: string | null;
}
export interface Desk { input: Input; report: Report; taken: string[] }
