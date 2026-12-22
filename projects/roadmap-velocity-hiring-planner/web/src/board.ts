export type Change = { type: string; itemId?: number; stream?: string; sprint?: number; engineerId?: number; hireId?: number };
export type Item = {
  id: number; name: string; customer: string; promised: boolean; points: Record<string, number>;
  target: string; status: string; heldUpBy: string | null; typical: string | null; slow: string | null;
};
export type Stream = { stream: string; velocity: number; slowVelocity: number; demand: number; capacity: number; shortBy: number; shortAtSprint: number | null };
export type Board = {
  sprints: { sprint: number; ends: string }[];
  earliestHireSprint: number;
  engineers: { id: number; name: string; stream: string }[];
  items: Item[];
  streams: Stream[];
  summary: { onTrack: number; atRisk: number; misses: number; deferred: number; promisedLate: number };
  hires: { id: number; stream: string; startSprint: number }[];
  transfers: { engineerId: number; toStream: string }[];
  about: string | null;
  options: { label: string; change: Change; onTrack: number; atRisk: number; misses: number; better: string[]; worse: string[] }[];
  report: string;
  lastSent: { id: number; body: string } | null;
};

export const statusClass = (status: string) => status.toLowerCase().replace(" ", "-");

export const loadShare = (s: Stream) => (s.capacity > 0 ? s.demand / s.capacity : s.demand > 0 ? Infinity : 0);

export function headline({ summary }: Board): string {
  if (summary.promisedLate > 0) return `${summary.promisedLate} customer promise${summary.promisedLate > 1 ? "s" : ""} will not be kept on this plan`;
  if (summary.misses > 0) return "Every customer promise holds, but the roadmap does not fit";
  if (summary.atRisk > 0) return "The roadmap fits only if the team keeps its normal pace";
  return "The roadmap fits, even in a slow run";
}

export function streamOf(board: Board, engineerId: number): string {
  return board.transfers.find((t) => t.engineerId === engineerId)?.toStream
    ?? board.engineers.find((e) => e.id === engineerId)!.stream;
}
