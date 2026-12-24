export type Box = { sent: number; good: number; failed: number; waiting: number; share: number | null; p50: number | null; p99: number | null };
export type Line = { at: number; text: string };
export type Row = {
  area: string; layout: string; limited: boolean; at: string; seconds: number; window: [number, number];
  boxes: Record<string, Box>; routes: Record<string, { sent: number; good: number; share: number | null }>;
  limits: { what: string; after: number }[]; lines: Line[]; recovered_in: number; through?: boolean; slices: string[][];
};
export type Live = { area: string; layout: string; counted: boolean; limited: boolean; boxes: Record<string, Box>; lines: Line[] };
export type Move = { what: string; layout: string; at: string; seconds: number; sent: number; failed: number; late: number; most_processes: number; refused: string };
export type Cost = { area: string; at: string; boxes: Record<string, Box>; processes: number };
export type Worker = {
  name: string; pid: number; areas: string[]; loop_blocked?: number; threads?: number; threads_max?: number;
  connections?: number; connections_max?: number;
};
export type Task = { what: string; by: string; step: string; running: number; left: number };
export type State = {
  status: string; error: string; layout: "one" | "slices"; task: Task | null; areas: Record<string, string>;
  slices: { areas: string[]; processes: number }[]; workers: Worker[];
  grids: { one: Record<string, Row>; slices: Record<string, Row> }; live: Live | null; last: Row | null; move: Move | null;
  migrations: { with?: Row; without?: Row }; costs: { one?: Cost; slices?: Cost }; rush_rate: number;
};
export type Step = { file: string; line: number; function: string };
export type Finding = {
  rule: string; file: string; line: number; callee: string; message: string; chain: Step[]; routes: string[];
  area: string; areas: string[]; host: string; table: string;
};
export type Route = {
  method: string; path: string; area: string; is_async: boolean; uses_thread: boolean; uses_db: boolean;
  tables: string[]; hosts: string[];
};
export type Cell = { lost: number; stays: number; via: string[] };
export type Plan = {
  slices: { areas: string[]; processes: number; connections: number; requests_per_minute: number }[];
  score: number; fault_loss: number; peak_loss: number;
};
export type PlanSearch = {
  groupings: number; refused: number; exact: boolean; plans: Plan[]; today: Plan | null; reason: string; formula: string;
  connections: { steady: number; limit: number; reserved: number; largest_slice: number }; measured_rows?: string[];
};
export type Check = {
  scan: {
    routes: Route[]; findings: Finding[]; unfollowed: { file: string; line: number; call: string; why: string }[];
    unreadable: { file: string; line: number; why: string }[]; skipped: { file: string; line: number; why: string }[];
    middleware: { file: string; line: number; name: string }[]; unjudged: string[]; files: number; followed: number;
    share_followed: number;
  };
  rules: Record<string, string>; traffic: { ignored: string[]; assumed: boolean };
  fate: { areas: string[]; grid: Record<string, Record<string, Cell>> }; plan: PlanSearch; terraform: string;
  refused?: { file: string; why: string }[];
};
export type Sample = { check: Check; example: string; processes: number; pool: number; files: Record<string, string> };
