export type Hold = { text: string; bad: boolean };
export type Kind = "call" | "cancel" | "lost" | "dropped" | "slow" | "late" | "crash" | "refused" | "stuck";
export type Event = { team: string; kind: Kind; text: string; path: string; fault: boolean; holds: Hold[] };
export type Failure = { rule: string; step: string; faults: number; title: string; events: Event[]; rest: (Hold & { team: string })[] };
export type Checked = { workflow: string; one: string; faults: number; states: number; lanes: string[]; failures: Failure[] };
export type Change = { owner: string; ours: boolean; ask: string; why: string; drill: string[]; proof: string };
export type Solved = { changes: Change[]; text: string; left: number; states: number };
export type Sample = { sets: { id: string; name: string; text: string }[] };
/** What the browser keeps for each sample: the text, the text before any change, the changes taken, and an edit not checked yet. */
export type Work = { text: string; before: string; taken: Change[]; draft?: string };
