import pg from "pg";

export type Q = Pick<pg.PoolClient, "query">;

export function connect(url = process.env.DATABASE_URL): pg.Pool {
  if (!url) throw new Error("DATABASE_URL is not set");
  return new pg.Pool({ connectionString: url, max: 8 });
}

export async function transaction<T>(pool: pg.Pool, fn: (tx: Q) => Promise<T>, reset = false): Promise<T> {
  const c = await pool.connect();
  try {
    await c.query("begin");
    // A reset takes the lock alone, so it never drops tables under a running step.
    await c.query(reset ? "select pg_advisory_xact_lock(1)" : "select pg_advisory_xact_lock_shared(1)");
    const out = await fn(c);
    await c.query("commit");
    return out;
  } catch (e) {
    await c.query("rollback");
    throw e;
  } finally {
    c.release();
  }
}

const SCHEMA = `
drop table if exists events, vendor_records, experts, projects, services;
create table projects (
  id int primary key,
  name text not null,
  field text not null,
  seats int not null check (seats > 0),
  due date not null
);
create table experts (
  id int primary key,
  project_id int not null references projects(id),
  name text not null,
  legal_name text not null,
  id_document_name text not null,
  country text not null,
  score int not null check (score between 0 and 100),
  rubric jsonb not null,
  step text not null check (step in ('review','identity','contract','payout','access','active')),
  state text not null check (state in ('queued','waiting','review','failed','active','rejected')),
  problem text,
  attempts int not null default 0,
  run_after timestamptz not null default now(),
  step_since timestamptz not null default now(),
  version int not null default 1,
  signed boolean not null default false,
  lose_reply boolean not null default false
);
create index experts_due on experts (run_after) where state = 'queued';
create index experts_project on experts (project_id);
create table vendor_records (
  idempotency_key text primary key,
  step text not null,
  expert_id int not null references experts(id),
  reference text not null,
  requests int not null default 1,
  created_at timestamptz not null default now()
);
create table events (
  id bigserial primary key,
  expert_id int references experts(id),
  at timestamptz not null default now(),
  actor text not null,
  message text not null
);
create index events_expert on events (expert_id, id);
create table services (name text primary key, up boolean not null);
`;

const PROJECTS = [
  [1, "Radiology report grading", "Medicine", 5, 3],
  [2, "Contract law reasoning", "Law", 4, 6],
  [3, "Python code review", "Software", 4, 10],
] as const;

type Seed = {
  id: number; project: number; name: string; country: string; score: number;
  step: string; state: string; problem?: string; attempts?: number; hours: number;
  idName?: string; signed?: boolean; loseReply?: boolean;
};

const EXPERTS: Seed[] = [
  { id: 101, project: 1, name: "Priya Raman", country: "India", score: 91, step: "active", state: "active", hours: 50, signed: true },
  { id: 102, project: 1, name: "Daniel Okafor", country: "Nigeria", score: 88, step: "active", state: "active", hours: 30, signed: true },
  { id: 103, project: 1, name: "Maria Gonzalez", country: "Mexico", score: 86, step: "identity", state: "failed", problem: "Identity check: the name on the profile does not match the ID document", attempts: 1, hours: 41, idName: "Maria Gonzalez Ruiz" },
  { id: 104, project: 1, name: "Kenji Watanabe", country: "Japan", score: 84, step: "payout", state: "failed", problem: "Payments service timed out after 3 tries", attempts: 3, hours: 19, signed: true },
  { id: 105, project: 1, name: "Amara Diallo", country: "Senegal", score: 69, step: "review", state: "review", hours: 27 },
  { id: 106, project: 1, name: "Lukas Weber", country: "Germany", score: 93, step: "contract", state: "queued", hours: 1, signed: true, loseReply: true },
  { id: 201, project: 2, name: "Sofia Rossi", country: "Italy", score: 90, step: "active", state: "active", hours: 70, signed: true },
  { id: 202, project: 2, name: "Tomás Ferreira", country: "Portugal", score: 82, step: "contract", state: "waiting", problem: "Waiting for the expert to sign the contract", hours: 63 },
  { id: 203, project: 2, name: "Grace Mutua", country: "Kenya", score: 87, step: "payout", state: "failed", problem: "Payments service timed out after 3 tries", attempts: 3, hours: 18, signed: true },
  { id: 204, project: 2, name: "Omar Haddad", country: "Jordan", score: 66, step: "review", state: "review", hours: 8 },
  { id: 301, project: 3, name: "Hannah Kim", country: "South Korea", score: 95, step: "active", state: "active", hours: 12, signed: true },
  { id: 302, project: 3, name: "Arjun Mehta", country: "India", score: 89, step: "payout", state: "failed", problem: "Payments service timed out after 3 tries", attempts: 3, hours: 17, signed: true },
  { id: 303, project: 3, name: "Elena Petrova", country: "Bulgaria", score: 85, step: "contract", state: "waiting", problem: "Waiting for the expert to sign the contract", hours: 9 },
];

export const RUBRIC = ["Subject knowledge", "Reasoning", "Written English"];

export async function seed(pool: pg.Pool): Promise<void> {
  await transaction(pool, async (tx) => {
    await tx.query(SCHEMA);
    for (const [id, name, field, seats, days] of PROJECTS)
      await tx.query("insert into projects values ($1,$2,$3,$4, current_date + $5::int)", [id, name, field, seats, days]);
    for (const e of EXPERTS) {
      const rubric = RUBRIC.map((label, i) => ({ label, score: Math.min(100, Math.max(0, e.score + [3, -5, 2][(e.id + i) % 3]!)) }));
      await tx.query(
        `insert into experts (id, project_id, name, legal_name, id_document_name, country, score, rubric, step, state, problem, attempts, step_since, signed, lose_reply)
         values ($1,$2,$3,$3,$4,$5,$6,$7,$8,$9,$10,$11, now() - make_interval(hours => $12), $13, $14)`,
        [e.id, e.project, e.name, e.idName ?? e.name, e.country, e.score, JSON.stringify(rubric), e.step, e.state, e.problem ?? null, e.attempts ?? 0, e.hours, e.signed ?? false, e.loseReply ?? false],
      );
      await tx.query("insert into events (expert_id, actor, message, at) values ($1,'workflow',$2, now() - make_interval(hours => $3))", [
        e.id, e.problem ?? `AI interview scored ${e.score}`, e.hours,
      ]);
    }
    await tx.query("insert into services values ('payments', false)");
  }, true);
}
