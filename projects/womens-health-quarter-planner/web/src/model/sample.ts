import type { Launch, Quarter } from "./types";

type Row = Omit<Launch, "id" | "must" | "needs" | "narrowClaim" | "narrowKeeps" | "ruling" | "beta" | "review"> & Partial<Launch> & { hours: number[] };

const make = ({ hours: [science, clinical, privacy, regulatory], ...r }: Row): Launch => ({
  id: r.name, must: false, needs: "", narrowClaim: "", narrowKeeps: 100, ruling: "", beta: null, ...r,
  review: { science, clinical, privacy, regulatory },
});

export const sample = (): Quarter => ({
  weeks: 13,
  overrun: 15,
  maxMoves: 3,
  hours: { science: 24, clinical: 16, privacy: 12, regulatory: 12 },
  teams: [
    { id: "Cycle Insights", engineers: 8, live: 2, smallest: 6, finishedBefore: 10, finishedWith: 13, failedBefore: 5, failedWith: 5 },
    { id: "Life Stages", engineers: 7, live: 1, smallest: 6, finishedBefore: 9, finishedWith: 12, failedBefore: 4, failedWith: 9 },
    { id: "Daily Experience", engineers: 7, live: 2, smallest: 4, finishedBefore: 12, finishedWith: 17, failedBefore: 6, failedWith: 6 },
    { id: "Health Platform", engineers: 6, live: 2, smallest: 5, finishedBefore: 8, finishedWith: 9, failedBefore: 3, failedWith: 3 },
  ],
  launches: [
    make({
      name: "Symptom journal redesign", team: "Daily Experience", healthWeeks: 1, ordinaryWeeks: 7, hours: [8, 72, 8, 4],
      claim: "Log symptoms in fewer taps and see them next to your cycle.",
      outcome: "logged symptoms in 3 weeks of 4", reach: 900000, plannedLift: 6, worthLift: 2,
      beta: { members: 24000, helped: 7464, controlMembers: 24000, controlHelped: 7416 },
    }),
    make({
      name: "Cycle phase service", team: "Health Platform", healthWeeks: 4, ordinaryWeeks: 4, hours: [16, 0, 8, 0],
      claim: "", outcome: "shared work, no screen of its own", reach: 0, plannedLift: 0, worthLift: 0,
    }),
    make({
      name: "Irregular cycle estimates", team: "Cycle Insights", must: true, needs: "Cycle phase service",
      healthWeeks: 6, ordinaryWeeks: 3, hours: [16, 14, 0, 6],
      claim: "Estimates when your next period may start, even when your cycle length varies.",
      outcome: "had a period within 2 days of the estimate", reach: 310000, plannedLift: 12, worthLift: 3,
      beta: { members: 6000, helped: 3060, controlMembers: 6000, controlHelped: 2460 },
    }),
    make({
      name: "Hormonal contraception view", team: "Cycle Insights", healthWeeks: 4, ordinaryWeeks: 14, hours: [8, 16, 6, 6],
      claim: "Adjusts your cycle view when you use hormonal contraception.",
      narrowClaim: "Hides cycle phases that do not apply to you.", narrowKeeps: 60,
      outcome: "said the cycle view matched their month", reach: 420000, plannedLift: 10, worthLift: 3,
    }),
    make({
      name: "Perimenopause check-in", team: "Life Stages", healthWeeks: 5, ordinaryWeeks: 4, hours: [16, 20, 8, 6],
      claim: "Detects early perimenopause from your temperature and symptoms.",
      narrowClaim: "Shows how your temperature and symptoms change over the months, to talk through with your clinician.", narrowKeeps: 75,
      outcome: "brought their record to a clinic visit", reach: 260000, plannedLift: 14, worthLift: 3,
      beta: { members: 3000, helped: 960, controlMembers: 3000, controlHelped: 600 },
    }),
    make({
      name: "Postpartum recovery view", team: "Life Stages", healthWeeks: 4, ordinaryWeeks: 3, hours: [8, 16, 6, 5],
      claim: "Shows how your sleep and resting heart rate settle in the months after birth.",
      outcome: "said they knew what was typical for their week", reach: 95000, plannedLift: 18, worthLift: 4,
      beta: { members: 1800, helped: 1026, controlMembers: 1800, controlHelped: 720 },
    }),
    make({
      name: "Pregnancy week insights", team: "Life Stages", healthWeeks: 4, ordinaryWeeks: 4, hours: [8, 16, 4, 5],
      claim: "Explains what is typical for sleep and temperature in each week of pregnancy.",
      outcome: "opened the insight in 3 weeks of 4", reach: 140000, plannedLift: 10, worthLift: 3,
      beta: { members: 400, helped: 212, controlMembers: 400, controlHelped: 188 },
    }),
  ],
});
