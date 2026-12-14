export type Kind = "forum" | "video" | "blog" | "reviews";

export interface Doc {
  id: string;
  kind: Kind;
  site: string;
  year: number;
  company: string;
  promo?: boolean;
  text: string;
}

export const TARGET = "Brightwater Logistics";
export const COMPANIES = ["Brightwater Logistics", "Cobalt Harbor Health"] as const;
export const KINDS: Kind[] = ["forum", "video", "blog", "reviews"];
export const CURRENT_YEAR = 2026;
export const MAX_AGE = 2;

export const CORPUS: Doc[] = [
  { id: "d1", kind: "forum", site: "forum-a.example", year: 2026, company: "Brightwater Logistics",
    text: "Did the Brightwater onsite last month. Four rounds in total: recruiter screen, a 60-minute live coding round, a system design round, and a behavioral round with the hiring manager. The whole process took 3 weeks from first call to offer." },
  { id: "d2", kind: "video", site: "video-a.example", year: 2026, company: "Brightwater Logistics",
    text: "In this walkthrough of the Brightwater loop the candidate says there were four rounds. The coding round is a 60-minute live coding session in TypeScript. System design asked how to build a job queue with idempotency and retries." },
  { id: "d3", kind: "blog", site: "eng-blog-a.example", year: 2025, company: "Brightwater Logistics",
    text: "How we interview at Brightwater. Our loop has four rounds. System design focuses on queue throughput, idempotency keys and multi-tenant isolation. We care about ownership and handling ambiguity in the behavioral round." },
  { id: "d4", kind: "reviews", site: "reviews-a.example", year: 2026, company: "Brightwater Logistics",
    text: "Interview experience: the process was 5 rounds including a take-home. Coding was a 45-minute pairing session. Offer came after 4 weeks. Base offered around $165k." },
  { id: "d5", kind: "forum", site: "forum-a.example", year: 2021, company: "Brightwater Logistics",
    text: "Brightwater interview 2021: three rounds, 30-minute coding on a whiteboard, system design on caching. Took 2 weeks." },
  { id: "d6", kind: "reviews", site: "reviews-b.example", year: 2025, company: "Brightwater Logistics",
    text: "Behavioral round was about conflict with a teammate and ownership of a failed launch. Salary range quoted by the recruiter was $160k to $175k, offer base $165k." },
  { id: "d7", kind: "blog", site: "careers-a.example", year: 2026, company: "Brightwater Logistics",
    text: "Brightwater Logistics hires backend engineers. Our process: a recruiter call, a technical interview, a system design interview and a final conversation. We move fast and decide within 3 weeks." },
  { id: "d8", kind: "video", site: "course-seller.example", year: 2026, company: "Brightwater Logistics", promo: true,
    text: "Pass the Brightwater interview guaranteed! Our course covers 4 rounds and a 90-minute coding test. Buy now." },
  { id: "d9", kind: "reviews", site: "reviews-a.example", year: 2026, company: "Cobalt Harbor Health",
    text: "Cobalt Harbor Health interview had six rounds, a 90-minute coding round, and a base of $140k. Process took 5 weeks." },
  { id: "d10", kind: "forum", site: "forum-b.example", year: 2026, company: "Cobalt Harbor Health",
    text: "Cobalt Harbor loop: five rounds. The behavioral round tests ownership. System design was about caching and multi-tenant isolation. A 45-minute coding screen came first." },
  { id: "d11", kind: "blog", site: "eng-blog-b.example", year: 2026, company: "Cobalt Harbor Health",
    text: "Cobalt Harbor Health engineering hiring: five rounds, with a 45-minute coding screen and a system design round about queue backpressure." },
];

export const TOPICS = [
  { id: "rounds", label: "Number of rounds", query: "how many interview rounds stages process" },
  { id: "coding", label: "Coding round", query: "coding round minutes live coding pairing" },
  { id: "design", label: "System design topics", query: "system design round topics queue caching" },
  { id: "behavioral", label: "Behavioral themes", query: "behavioral round questions ownership" },
  { id: "comp", label: "Compensation", query: "salary base offer compensation" },
  { id: "timeline", label: "Time to offer", query: "how long process weeks offer" },
] as const;
export type TopicId = (typeof TOPICS)[number]["id"];

export const INVENTED_CLAIM = { docId: "d3", topic: "timeline" as TopicId, value: "2 weeks", quote: "The loop takes about two weeks end to end." };

export const ADDITIVE: TopicId[] = ["design", "behavioral"];
