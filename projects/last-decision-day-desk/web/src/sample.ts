import type { Initiative, Option, Plan, Task } from "./engine";

/** Ten invented AI initiatives of an invented software group, as they stand on Monday 11 January 2027. */

const START = "2027-01-11";

type Line = [id: string, name: string, team: string, days: number, was: number, after?: string[]];

const WORK: Record<string, Line[]> = {
  "coding-agents": [
    ["agent-access", "Security review of agent access", "Security", 12, 6],
    ["agent-policy", "Repository rules for agents", "Developer tools", 3, 3, ["agent-access"]],
    ["agent-rollout", "Rollout to all engineering teams", "Developer tools", 4, 4, ["agent-policy"]],
  ],
  "test-writing": [
    ["test-pilot", "Pilot on four products", "Quality engineering", 8, 8],
    ["test-golive", "Test writing in every build", "Quality engineering", 5, 5, ["test-pilot"]],
  ],
  "model-gateway": [
    ["gateway-limits", "Spending limits per product", "Platform", 11, 5],
    ["gateway-live", "Gateway open to all products", "Platform", 3, 3, ["gateway-limits"]],
  ],
  "booking-assistant": [
    ["booking-build", "Assistant answers and changes bookings", "Gyms product", 7, 7],
    ["booking-beta", "Beta with six customers", "Gyms product", 6, 6, ["booking-build", "gateway-live", "help-articles"]],
    ["booking-launch", "Launch to gym customers", "Gyms commercial", 2, 2, ["booking-beta"]],
  ],
  "tee-pricing": [
    ["data-terms", "Customer data terms for AI features", "Legal", 13, 7],
    ["pricing-model", "Price hints checked on last season", "Golf product", 9, 9],
    ["pricing-launch", "Launch to golf clubs", "Golf commercial", 5, 5, ["data-terms", "pricing-model"]],
  ],
  "voice-notes": [
    ["voice-build", "Job notes from a voice recording", "Field service product", 5, 5],
    ["voice-review", "Security review of recordings", "Security", 14, 6, ["voice-build"]],
    ["voice-launch", "Launch to field service customers", "Field service product", 3, 3, ["voice-review", "gateway-live"]],
  ],
  "dispute-replies": [
    ["dispute-eval", "Replies checked on 200 closed disputes", "Payments", 9, 9],
    ["dispute-launch", "Launch to payment customers", "Payments", 4, 4, ["dispute-eval", "gateway-live"]],
  ],
  "ticket-answers": [
    ["help-articles", "Clean-up of help articles", "Customer support", 8, 8],
    ["ticket-launch", "Suggested answers for all agents", "Customer support", 4, 4, ["help-articles"]],
  ],
  "invoice-matching": [
    ["invoice-feed", "Invoice feed from four units", "Finance systems", 7, 7],
    ["invoice-launch", "Matching for the month end", "Finance", 5, 5, ["invoice-feed"]],
  ],
  "fault-forecast": [
    ["fault-data", "Two years of machine readings", "Laundry product", 14, 8],
    ["fault-launch", "Fault alerts for laundry operators", "Laundry product", 5, 5, ["fault-data"]],
  ],
};

type Head = [id: string, name: string, unit: string, strand: string, reported: Initiative["reported"], commit: string, weekly_k: number, update: string];

const HEADS: Head[] = [
  ["coding-agents", "Coding agents for all engineers", "Group engineering", "Engineering", "green", "2027-01-29", 160,
    "Good progress. The rules are drafted and team leads are keen. Security review of agent access is still running."],
  ["test-writing", "Automated test writing", "Group engineering", "Engineering", "green", "2027-01-29", 60,
    "The pilot runs on four products and is on plan."],
  ["model-gateway", "Shared model gateway", "Platform", "Engineering", "amber", "2027-02-02", 0,
    "Spending limits per product took longer than planned. We are close."],
  ["booking-assistant", "Booking assistant", "Gyms", "Customer products", "green", "2027-02-05", 180,
    "Our own work is on time. We are ready for the beta as soon as the gateway opens."],
  ["tee-pricing", "Tee time price hints", "Golf", "Customer products", "green", "2027-02-01", 120,
    "The price hints look strong. Legal is working on the data terms."],
  ["voice-notes", "Job notes by voice", "Field service", "Customer products", "green", "2027-02-02", 100,
    "The build is on plan. Then security looks at the recordings."],
  ["dispute-replies", "Dispute reply drafts", "Payments", "Customer products", "green", "2027-02-05", 90,
    "Evaluation is on plan."],
  ["ticket-answers", "Suggested support answers", "Customer support", "Internal work", "green", "2027-02-12", 50,
    "The first agents like the suggestions. The clean-up of help articles is bigger than we thought and will now be ready on 29 January. "
    + "Our own launch still fits."],
  ["invoice-matching", "Invoice matching", "Finance", "Internal work", "green", "2027-01-29", 40,
    "Three of four feeds are in. No concerns."],
  ["fault-forecast", "Machine fault alerts", "Laundry", "Customer products", "amber", "2027-01-29", 20,
    "The two years of machine readings arrive slowly and may be a few days late."],
];

const OPTIONS: Option[] = [
  { id: "lend-access", task: "agent-access", kind: "help", label: "Lend the spare reviewer to the review of agent access", decider: "Head of Security",
    lead: 2, amount: 2, cost_k: 10, uses: "the spare security reviewer" },
  { id: "lend-voice", task: "voice-review", kind: "help", label: "Lend the spare reviewer to the review of recordings", decider: "Head of Security",
    lead: 2, amount: 2, cost_k: 10, uses: "the spare security reviewer" },
  { id: "outside-voice", task: "voice-review", kind: "help", label: "Book an outside reviewer for the recordings", decider: "Head of Field service",
    lead: 6, amount: 2, cost_k: 35 },
  { id: "pilot-gateway", task: "booking-beta", kind: "skip", skips: "gateway-live", label: "Run the gym beta on the pilot gateway", decider: "Head of Platform",
    lead: 1, amount: 0, cost_k: 15 },
  { id: "standard-terms", task: "data-terms", kind: "cut", label: "Use the standard data terms for the first clubs", decider: "General Counsel",
    lead: 1, amount: 6, cost_k: 12 },
  { id: "booking-articles", task: "help-articles", kind: "cut", label: "Clean up only the articles about bookings first", decider: "Head of Customer support",
    lead: 1, amount: 8, cost_k: 8 },
  { id: "fewer-machines", task: "fault-data", kind: "help", label: "Pay the machine supplier for a bulk export", decider: "Head of Laundry",
    lead: 3, amount: 3, cost_k: 60 },
];

export function sample(): Plan {
  const tasks: Task[] = Object.entries(WORK).flatMap(([initiative, lines]) =>
    lines.map(([id, name, team, days, was, after = []]) => ({ id, initiative, name, owner: team, team, days, was, after })));
  return {
    start: START,
    tasks,
    options: OPTIONS.map((o) => ({ ...o })),
    initiatives: HEADS.map(([id, name, unit, strand, reported, commit, weekly_k, update]) => ({
      id, name, unit, owner: `Lead, ${name}`, strand, reported, launch: WORK[id][WORK[id].length - 1][0], commit, weekly_k, update,
    })),
  };
}
