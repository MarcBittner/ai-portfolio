export type Status = "DUE" | "PAID" | "MOVED" | "UNKNOWN" | "NEEDS_PERSON";
export type Advance = { memberId: string; amountCents: number; dueDate: string; status: Status };
export type Board = { runDate: string; debitsAtBank: number; rows: { advance: Advance; balanceCents: number; latest: string }[] };
export type Member = { advance: Advance; answer: string; events: { happenedOn: string; detail: string }[] };
export type Plan = { millis: number; rowsRead: number; pagesRead: number; steps: string[] };
export type Comparison = { sql: string; tableRows: number; withoutIndex: Plan; withIndex: Plan };
