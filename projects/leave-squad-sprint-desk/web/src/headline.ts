export type Story = {
  id: string; title: string; domain: string; owner: string; points: number; status: string;
  writes: string[]; blocker: string | null; unblock: string | null; event: string | null;
};
export type Line = { story: Story; atRisk: boolean; why: string | null; crosses: string[] };
export type Load = { name: string; goal: string; assigned: number; capacity: number; goalCovered: boolean; suggestStory: string | null };
export type Board = {
  sprint: number; day: number; length: number; pointsDone: number; pointsOpen: number; pointsAtRisk: number;
  blocked: number; crossings: number; domains: string[]; stories: Line[]; team: Load[];
};

export function headline(b: Board): string {
  if (b.pointsAtRisk === 0) return "Everything left in the sprint fits.";
  return `${b.pointsAtRisk} of ${b.pointsOpen} open points will miss the sprint. ${b.blocked === 1 ? "1 story is" : `${b.blocked} stories are`} blocked.`;
}
