import { LANES, VERSIONS, classify, type Lane, type Version } from "./board";

export const LABELLED: [Lane, string][] = [
  ["goal", "Goal: double weekly active boards by spring."],
  ["goal", "We want new accounts to invite a teammate on day one."],
  ["goal", "Success looks like half of trials finishing a first workshop."],
  ["goal", "Reduce the time from signup to a useful board."],
  ["goal", "Our objective is fewer abandoned drafts."],
  ["goal", "Increase paid conversion among small teams."],
  ["audience", "Our users are product managers at mid-size companies."],
  ["audience", "Primary audience is workshop facilitators."],
  ["audience", "Target admins who roll tools out to a whole department."],
  ["audience", "For consultants who run discovery sessions with clients."],
  ["audience", "Buyers are heads of design."],
  ["audience", "Managers with remote teams feel this most."],
  ["idea", "We could turn a transcript into grouped sticky notes."],
  ["idea", "Idea: a template picker that reads the meeting title."],
  ["idea", "Let people ask the canvas to cluster duplicates."],
  ["idea", "Add a summary frame at the end of every session."],
  ["idea", "A voting round built into the generated board."],
  ["idea", "Offer one-click export to the issue tracker."],
  ["risk", "Risk: summaries misquote what people said."],
  ["risk", "The model might invent decisions that never happened."],
  ["risk", "Token spend could outrun the free plan."],
  ["risk", "Generation is too slow for a live meeting."],
  ["risk", "Private comments may leak into a shared frame."],
  ["risk", "I am worried that users stop reading the board."],
  ["risk", "Launch depends on a security review we have not booked."],
  ["question", "Do facilitators want this before or during the meeting?"],
  ["question", "Who owns the board after the workshop?"],
  ["question", "It is unclear whether admins will allow it."],
  ["question", "How much latency will people accept?"],
  ["question", "Pricing for heavy accounts is still undecided."],
  ["next", "Next step: interview five facilitators."],
  ["next", "Draft the prompt and a test set by Friday."],
  ["next", "Ship to ten early access accounts next week."],
  ["next", "Set up a dashboard for cost per board."],
  ["next", "Schedule a design review with the whole squad."],
  ["next", "Run the prototype on three past workshops."],
];

export interface Score { version: Version; accuracy: number; perLane: { lane: Lane; total: number; recall: number; precision: number | null }[] }

export function score(version: Version): Score {
  const got = LABELLED.map(([want, line]) => [want, classify(line, version)] as const);
  const perLane = LANES.map((lane) => {
    const wanted = got.filter(([w]) => w === lane);
    const said = got.filter(([, g]) => g === lane);
    const hit = wanted.filter(([, g]) => g === lane).length;
    return { lane, total: wanted.length, recall: hit / wanted.length, precision: said.length ? hit / said.length : null };
  });
  return { version, accuracy: got.filter(([w, g]) => w === g).length / got.length, perLane };
}

/** Ship only if overall accuracy does not drop and no single lane loses more than 5 points of recall. */
export function gate(candidate: Version, current: Version = "v1") {
  const a = score(current);
  const b = score(candidate);
  const regressions = b.perLane
    .filter((l, i) => a.perLane[i].recall - l.recall > 0.05)
    .map((l) => `${l.lane} recall falls from ${pct(a.perLane.find((x) => x.lane === l.lane)!.recall)} to ${pct(l.recall)}`);
  if (b.accuracy < a.accuracy) regressions.unshift(`overall accuracy falls from ${pct(a.accuracy)} to ${pct(b.accuracy)}`);
  return { current: a, candidate: b, ship: regressions.length === 0, regressions, cases: LABELLED.length };
}

/** v3 is also compared against v2, the stronger candidate, to show what trimming it costs. */
export const baselineFor = (v: Version): Version => (v === VERSIONS[2] ? "v2" : "v1");
export const pct = (x: number) => `${Math.round(x * 100)}%`;
