import { PGlite } from "@electric-sql/pglite";

// A null dedupe_key never collides, so "protections off" runs on the same schema.
const SCHEMA = `
create table signup_requests (idempotency_key text primary key, subscription_id int not null);
create table members (id serial primary key, email text not null);
create table subscriptions (id serial primary key, member_id int not null references members, price_cents int not null, status text not null default 'pending');
create table outbox (id serial primary key, subscription_id int not null references subscriptions, published boolean not null default false);
create table queue (id serial primary key, event_id int not null, subscription_id int not null, visible_at int not null default 0, receives int not null default 0, done boolean not null default false);
create table processor_charges (id serial primary key, dedupe_key text unique, amount_cents int not null);
create table conversions (id serial primary key, dedupe_key text unique, subscription_id int not null);
`;

const TABLES = "signup_requests, members, subscriptions, outbox, queue, processor_charges, conversions";
const PRICE_CENTS = 800;
const VISIBILITY_S = 30;
const MAX_RECEIVES = 3;

export type Fault = "none" | "double_click" | "crash_before_publish" | "publish_twice" | "processor_timeout" | "worker_crash" | "card_declined";

export const SCENARIOS: { id: Fault; name: string; story: string }[] = [
  { id: "double_click", name: "Double click on Subscribe", story: "The reader presses Subscribe twice. The browser sends the same request, with the same idempotency key, two times." },
  { id: "processor_timeout", name: "Payment times out", story: "The payment processor takes the money, then the reply is lost. The queue redelivers the message and billing tries again." },
  { id: "publish_twice", name: "Event sent twice", story: "The publisher sends the signup event, then restarts before it can mark it as sent. It sends it again." },
  { id: "worker_crash", name: "Worker crashes", story: "The billing worker charges the card and dies before it acknowledges the message." },
  { id: "crash_before_publish", name: "Crash after saving", story: "The web server saves the new subscriber and dies before it tells billing." },
  { id: "card_declined", name: "Card declined", story: "The card is refused every time. After three tries the message goes to the dead-letter list for a person." },
  { id: "none", name: "Nothing fails", story: "One reader subscribes and every step works." },
];

export type Step = { at: number; who: string; what: string };
export type Outcome = {
  fault: Fault; safe: boolean; steps: Step[];
  members: number; charges: number; charged_cents: number; active: number; conversions: number; dead_letters: number;
  ok: boolean; verdict: string;
};

export async function openDb(): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  return db;
}

export async function runScenario(db: PGlite, fault: Fault, safe: boolean): Promise<Outcome> {
  await db.exec(`truncate ${TABLES} restart identity cascade`);
  const steps: Step[] = [];
  let clock = 0;
  const log = (who: string, what: string) => steps.push({ at: clock, who, what });
  const one = async <T>(sql: string, args: unknown[] = []) => (await db.query<T>(sql, args)).rows[0];

  async function signup(key: string) {
    if (safe) {
      const seen = await one<{ subscription_id: number }>("select subscription_id from signup_requests where idempotency_key = $1", [key]);
      if (seen) return log("web", `same idempotency key: returned subscription ${seen.subscription_id}, wrote nothing`);
    }
    const sub = await db.transaction(async (tx) => {
      const m = (await tx.query<{ id: number }>("insert into members (email) values ('visitor@example.com') returning id")).rows[0]!;
      const s = (await tx.query<{ id: number }>("insert into subscriptions (member_id, price_cents) values ($1, $2) returning id", [m.id, PRICE_CENTS])).rows[0]!;
      if (safe) {
        await tx.query("insert into signup_requests values ($1, $2)", [key, s.id]);
        await tx.query("insert into outbox (subscription_id) values ($1)", [s.id]);
      }
      return s.id;
    });
    log("web", safe ? `saved subscriber, subscription ${sub} and its event in one transaction` : `saved subscriber and subscription ${sub}`);
    if (fault === "crash_before_publish") return log("web", "server crashed before replying");
    if (!safe) {
      await db.query("insert into queue (event_id, subscription_id) values ($1, $1)", [sub]);
      log("web", "sent the event straight to the queue");
    }
  }

  async function publish() {
    const rows = (await db.query<{ id: number; subscription_id: number }>("select * from outbox where not published order by id")).rows;
    for (const r of rows) {
      const send = () => db.query("insert into queue (event_id, subscription_id) values ($1, $2)", [r.id, r.subscription_id]);
      await send();
      log("publisher", `sent event ${r.id} from the outbox`);
      if (fault === "publish_twice") {
        await send();
        log("publisher", `restarted before marking it sent: sent event ${r.id} again`);
      }
      await db.query("update outbox set published = true where id = $1", [r.id]);
    }
    if (!safe && fault === "publish_twice") {
      await db.exec("insert into queue (event_id, subscription_id) select event_id, subscription_id from queue limit 1");
      log("publisher", "retried the send: the event is on the queue twice");
    }
  }

  async function consume() {
    let timedOut = false;
    let crashed = false;
    for (;;) {
      const msg = await one<{ id: number; event_id: number; subscription_id: number; receives: number; visible_at: number }>(
        "select * from queue where not done and receives < $1 order by visible_at, id limit 1", [MAX_RECEIVES]);
      if (!msg) return;
      clock = Math.max(clock, msg.visible_at);
      await db.query("update queue set receives = receives + 1, visible_at = $2 where id = $1", [msg.id, clock + VISIBILITY_S]);
      log("billing", `received event ${msg.event_id}, try ${msg.receives + 1}`);
      if (fault === "card_declined") {
        log("billing", "card declined; not acknowledged");
        continue;
      }
      const key = safe ? `sub-${msg.subscription_id}-first-charge` : null;
      const charged = await one("insert into processor_charges (dedupe_key, amount_cents) values ($1, $2) on conflict (dedupe_key) do nothing returning id", [key, PRICE_CENTS]);
      log("processor", charged ? "charged $8.00" : "same idempotency key: returned the first charge, no new money moved");
      if (fault === "processor_timeout" && !timedOut) {
        timedOut = true;
        log("billing", "reply from the processor was lost; not acknowledged");
        continue;
      }
      await db.query("update subscriptions set status = 'active' where id = $1", [msg.subscription_id]);
      const counted = await one("insert into conversions (dedupe_key, subscription_id) values ($1, $2) on conflict (dedupe_key) do nothing returning id", [key, msg.subscription_id]);
      log("attribution", counted ? "counted one conversion" : "conversion already counted");
      if (fault === "worker_crash" && !crashed) {
        crashed = true;
        log("billing", "worker crashed before acknowledging");
        continue;
      }
      await db.query("update queue set done = true where id = $1", [msg.id]);
      log("billing", "acknowledged");
    }
  }

  await signup("join-7f3a");
  if (fault === "double_click") await signup("join-7f3a");
  if (safe) await publish();
  else if (fault === "publish_twice") await publish();
  await consume();

  const c = (await one<Record<string, number>>(`select
    (select count(*) from members)::int members,
    (select count(*) from processor_charges)::int charges,
    (select coalesce(sum(amount_cents), 0) from processor_charges)::int charged_cents,
    (select count(*) from subscriptions where status = 'active')::int active,
    (select count(*) from conversions)::int conversions,
    (select count(*) from queue where not done and receives >= ${MAX_RECEIVES})::int dead_letters`))!;
  const want = fault === "card_declined" ? 0 : 1;
  const ok = c.members === 1 && c.charges === want && c.active === want && c.conversions === want && (fault !== "card_declined" || c.dead_letters >= 1);
  const verdict = fault === "card_declined" && ok ? "No charge, subscription stays pending, one message waits for a person."
    : ok ? "One subscriber, one charge, one conversion."
    : c.charges === 0 ? "The subscriber was saved but never charged and never activated."
    : `${c.members} subscriber record(s), ${c.charges} charge(s) of $8.00, ${c.conversions} conversion(s) counted.`;
  return { fault, safe, steps, members: c.members!, charges: c.charges!, charged_cents: c.charged_cents!, active: c.active!, conversions: c.conversions!, dead_letters: c.dead_letters!, ok, verdict };
}

export async function failureTable(db: PGlite) {
  const rows = [];
  for (const s of SCENARIOS) {
    const on = await runScenario(db, s.id, true);
    const off = await runScenario(db, s.id, false);
    rows.push({ id: s.id, name: s.name, on: { ok: on.ok, verdict: on.verdict }, off: { ok: off.ok, verdict: off.verdict } });
  }
  return rows;
}
