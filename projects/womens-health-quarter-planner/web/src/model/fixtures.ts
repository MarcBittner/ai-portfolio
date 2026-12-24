import type { Launch, Quarter, Team } from "./types";

export const launch = (p: Partial<Launch> = {}): Launch => ({
  id: "a", name: p.id ?? "a", team: "t", must: false, healthWeeks: 0, ordinaryWeeks: 0,
  review: { science: 0, clinical: 0, privacy: 0, regulatory: 0 }, needs: "", claim: "", narrowClaim: "",
  narrowKeeps: 100, ruling: "", outcome: "", reach: 1000, plannedLift: 10, worthLift: 1, beta: null, ...p,
});

export const team = (p: Partial<Team> = {}): Team => ({
  id: "t", engineers: 2, live: 0, smallest: 0, finishedBefore: 10, finishedWith: 10, failedBefore: 5, failedWith: 5, ...p,
});

export const quarter = (p: Partial<Quarter> = {}): Quarter => ({
  weeks: 13, overrun: 0, maxMoves: 3,
  hours: { science: 10, clinical: 10, privacy: 10, regulatory: 10 }, teams: [team()], launches: [launch()], ...p,
});
