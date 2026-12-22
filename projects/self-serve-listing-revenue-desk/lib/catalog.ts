export type ProductId = "promoted-event" | "featured-listing";
export type JobId = "fill-a-date" | "be-found" | "announce" | "slow-days";

export const PRODUCTS: Record<ProductId, { name: string; monthly: number }> = {
  "promoted-event": { name: "Promoted event", monthly: 29 },
  "featured-listing": { name: "Featured business listing", monthly: 39 },
};

export const ONE_TIME_PRICE = 49;

export interface Job {
  id: JobId;
  short: string;
  statement: string;
  product: ProductId;
  recurringNeed: boolean;
  push: string;
  pull: string;
  habit: string;
  anxiety: string;
  quote: string;
  bet: { change: string; owner: string; measure: string; stopIf: string };
}

export const JOBS: Job[] = [
  {
    id: "fill-a-date",
    short: "Fill the room for a date",
    statement: "When I have a class or show on the calendar, I want neighbours to hear about it in time, so I can fill the seats.",
    product: "promoted-event",
    recurringNeed: true,
    push: "Half-empty Saturdays and a rent bill",
    pull: "Readers already look for weekend plans",
    habit: "Posting a flyer and a social post",
    anxiety: "Paying and seeing nobody new walk in",
    quote: "I do not care about impressions. I care whether the 2pm class has twelve people in it.",
    bet: { change: "Show tickets or RSVPs per event in the renewal email", owner: "Product lead, self-serve", measure: "Month-2 retention", stopIf: "Under 3 points better after two cohorts" },
  },
  {
    id: "be-found",
    short: "Be found when a neighbour needs us",
    statement: "When someone nearby suddenly needs my trade, I want to be the name they see first, so I can get the call.",
    product: "featured-listing",
    recurringNeed: true,
    push: "Referrals dried up and search ads cost too much",
    pull: "A local page people trust",
    habit: "Word of mouth and a fridge magnet",
    anxiety: "No way to tell which calls came from the listing",
    quote: "If two jobs a month come from it, I will never cancel. I just need to know they did.",
    bet: { change: "Add a tracked call number and a monthly calls report", owner: "Engineering lead, listings", measure: "Churn in months 3 to 6", stopIf: "Churn unchanged after 90 days" },
  },
  {
    id: "announce",
    short: "Announce we are new or changed",
    statement: "When we open or move, I want the neighbourhood to know once, so I can get first visits.",
    product: "featured-listing",
    recurringNeed: false,
    push: "Opening week is close and nobody knows",
    pull: "Local news readers like new places",
    habit: "A banner on the window",
    anxiety: "Being billed every month for a one-time thing",
    quote: "We opened in May. By July I was paying to announce something everyone had heard.",
    bet: { change: "Offer a one-time announcement at checkout", owner: "Product lead, self-serve", measure: "90-day revenue per checkout visitor", stopIf: "Holdout interval includes zero at full sample" },
  },
  {
    id: "slow-days",
    short: "Bring people in on slow days",
    statement: "When a weekday is quiet, I want to give regulars and newcomers a reason to come, so I can cover the shift.",
    product: "promoted-event",
    recurringNeed: true,
    push: "Staff on the clock with empty tables",
    pull: "A weekly event slot that repeats by itself",
    habit: "A chalkboard special",
    anxiety: "Discounting to people who would have come anyway",
    quote: "Trivia on Tuesdays pays for itself, as long as I do not have to re-enter it every week.",
    bet: { change: "Let an event repeat weekly from one order", owner: "Engineering lead, events", measure: "Share of buyers still active in month 3", stopIf: "Fewer than 20% use repeat in 30 days" },
  },
];

export const JOB_BY_ID = Object.fromEntries(JOBS.map((j) => [j.id, j])) as Record<JobId, Job>;
