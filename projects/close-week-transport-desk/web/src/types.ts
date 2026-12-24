export interface Transport {
  id: string; title: string; released: string; developer: string; objects: string[]; uses: string[];
  test: "passed" | "open" | "failed"; test_due: string | null; approver: string; in_close: boolean;
  miss_cost: number; day_cost: number; watcher: string; watch_hours: number; rework_hours: number; clean: boolean;
}
export interface Person { name: string; hours: number; close_hours: number; incident_hours: number }
export interface Calendar { first: string; second: string; freeze: string; reopen: string; nights: number }
export interface Desk {
  calendar: Calendar; queue: Transport[]; team: Person[];
  production: { id: string; title: string; released: string; objects: string[] }[];
}
export interface Problem { kind: "carried" | "undone" | "missing" | "untested pair"; object: string; change: string; by: string }
export interface Content { object: string; used_only: boolean; now: string[]; then: { id: string; state: "live" | "new" | "carried" | "undone" }[] }
export interface Row {
  id: string; window: 1 | 2 | 3; why: string; cost: number; if_tested: string[]; release_again: string[];
  production: { window: 1 | 2; problems: Problem[]; objects: Content[] };
}
export interface Move { kind: string; id: string; relief: Record<string, number>; text: string; saves: number; hours: number; who: string; into: string[]; out: string[] }
export interface Review {
  cost: number; exact: boolean; transports: Row[]; moves: Move[]; problems: number; memo: string;
  team: { name: string; free: number; used: number }[];
}
