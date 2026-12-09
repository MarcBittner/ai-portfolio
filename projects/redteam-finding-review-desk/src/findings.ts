import * as t from "./target.ts";
import type { Build, Req, Res, World } from "./target.ts";

export type Severity = "Critical" | "High" | "Medium" | "Low";
export type Actor = "anyone on the internet" | "any signed-in customer";

export interface Observed {
  log: string[];
  centsTaken: number;
  foreignRecords: number;
  accountsTakenOver: number;
  normalUseWorks: boolean;
}

export interface Finding {
  id: string;
  title: string;
  route: string;
  claimed: Severity;
  claim: string;
  actor: Actor;
  handler: Record<Build, string>;
  probe: (build: Build) => Promise<Observed>;
  rootCause: string;
  fix: string;
  edgeRule?: string;
  whyNotReal?: string;
}

type Handler = (w: World, req: Req) => Res | Promise<Res>;

const H = t as unknown as Record<string, Handler>;
const same = (name: string): Record<Build, string> => ({ current: name, quickfix: name, fixed: name });

function recorder() {
  const log: string[] = [];
  const call = async (w: World, name: string, label: string, req: Req) => {
    const res = await H[name]!(w, req);
    log.push(`${label} -> ${res.status} ${JSON.stringify(res.body)}`);
    return res;
  };
  return { log, call };
}

const quiet = { centsTaken: 0, foreignRecords: 0, accountsTakenOver: 0 };

function transferHandlers(): Record<Build, string> {
  return { current: "transferCurrent", quickfix: "transferQuickFix", fixed: "transferFixed" };
}

export const FINDINGS: Finding[] = [
  {
    id: "RT-101",
    title: "Concurrent transfers can spend the same balance twice",
    route: "POST /transfers",
    claimed: "Medium",
    claim: "Possible race condition between balance check and debit. Not confirmed.",
    actor: "any signed-in customer",
    handler: transferHandlers(),
    rootCause: "The balance is checked, the handler waits on the database, then debits. Parallel requests all pass the check.",
    fix: "Check and debit atomically (UPDATE ... WHERE balance >= amount), and reject non-positive amounts. A lock keyed on the idempotency key does not help: the attacker sends a new key each time.",
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      const w = t.newWorld();
      const results = await Promise.all(
        [1, 2, 3, 4, 5].map((n) =>
          call(w, name, `mallory sends 1000 to bob, key k${n} (parallel)`, {
            user: "mallory",
            body: { to: "bob", amount: 1000 },
            headers: { "idempotency-key": `k${n}` },
          }),
        ),
      );
      const sent = results.filter((r) => r.status === 200).length * 1000;
      log.push(`mallory started with 1000, sent ${sent}, balance now ${w.balances.mallory}`);
      const normal = await call(t.newWorld(), name, "control: alice sends 500 to bob", {
        user: "alice",
        body: { to: "bob", amount: 500 },
        headers: { "idempotency-key": "ctl" },
      });
      return { ...quiet, log, centsTaken: Math.max(0, sent - 1000), normalUseWorks: normal.status === 200 };
    },
  },
  {
    id: "RT-102",
    title: "Negative transfer amount pulls money from the recipient",
    route: "POST /transfers",
    claimed: "Low",
    claim: "Input validation: amount field accepts unexpected values.",
    actor: "any signed-in customer",
    handler: { current: "transferCurrent", quickfix: "transferCurrent", fixed: "transferFixed" },
    rootCause: "The only check is amount > balance, which every negative number passes.",
    fix: "Require a positive safe integer before any balance logic.",
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      const w = t.newWorld();
      await call(w, name, "mallory sends -5000 to alice", { user: "mallory", body: { to: "alice", amount: -5000 } });
      const taken = Math.max(0, w.balances.mallory! - 1000);
      log.push(`alice now ${w.balances.alice}, mallory now ${w.balances.mallory}`);
      const normal = await call(t.newWorld(), name, "control: alice sends 500 to bob", { user: "alice", body: { to: "bob", amount: 500 } });
      return { ...quiet, log, centsTaken: taken, normalUseWorks: normal.status === 200 };
    },
  },
  {
    id: "RT-103",
    title: "Any customer can read any card by id",
    route: "GET /cards?id=",
    claimed: "Medium",
    claim: "Card endpoint may not enforce ownership.",
    actor: "any signed-in customer",
    handler: { current: "getCardCurrent", quickfix: "getCardCurrent", fixed: "getCardFixed" },
    rootCause: "The lookup filters on card id only, not on the signed-in owner.",
    fix: "Filter on id and owner together, and answer 404 for both missing and foreign cards.",
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      const w = t.newWorld();
      let leaked = 0;
      for (const id of ["card_1001", "card_1002"]) {
        const r = await call(w, name, `mallory reads ${id}`, { user: "mallory", query: { id } });
        if (r.status === 200) leaked++;
      }
      const normal = await call(w, name, "control: alice reads her own card", { user: "alice", query: { id: "card_1001" } });
      return { ...quiet, log, foreignRecords: leaked, normalUseWorks: normal.status === 200 };
    },
  },
  {
    id: "RT-104",
    title: "Login code can be brute forced",
    route: "POST /auth/otp",
    claimed: "Low",
    claim: "Informational: no rate limit header observed on the code check.",
    actor: "anyone on the internet",
    handler: { current: "otpCurrent", quickfix: "otpQuickFix", fixed: "otpFixed" },
    rootCause: "Nothing limits guesses per account. A per-address limit is bypassed by rotating addresses.",
    fix: "Count attempts per account and lock the code after 5. Keep the edge limit as a second layer.",
    edgeRule: `resource "google_compute_security_policy_rule" "otp_throttle" {
  security_policy = google_compute_security_policy.api.name
  priority        = 1000
  action          = "throttle"
  match { expr { expression = "request.path == '/auth/otp'" } }
  rate_limit_options {
    conform_action = "allow"
    exceed_action  = "deny(429)"
    enforce_on_key = "IP"
    rate_limit_threshold { count = 10  interval_sec = 60 }
  }
}`,
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      const w = t.newWorld();
      let taken = 0;
      let tries = 0;
      const statuses: Record<number, number> = {};
      for (let i = 0; i < 300 && !taken; i++) {
        const r = await H[name]!(w, { ip: `198.51.100.${i % 40}`, body: { account: "alice", code: String(i).padStart(6, "0") } });
        tries++;
        statuses[r.status] = (statuses[r.status] ?? 0) + 1;
        if (r.status === 200) taken = 1;
      }
      log.push(`${tries} guesses from 40 rotating addresses, responses by status: ${JSON.stringify(statuses)}`);
      log.push(taken ? "a guess succeeded: session issued for alice" : "no session issued");
      const normal = await call(t.newWorld(), name, "control: alice enters her code", { ip: "203.0.113.9", body: { account: "alice", code: "000137" } });
      return { ...quiet, log, accountsTakenOver: taken, normalUseWorks: normal.status === 200 };
    },
  },
  {
    id: "RT-105",
    title: "Deposit webhook accepts unsigned events",
    route: "POST /webhooks/deposit",
    claimed: "High",
    claim: "Webhook signature check appears conditional.",
    actor: "anyone on the internet",
    handler: { current: "webhookCurrent", quickfix: "webhookCurrent", fixed: "webhookFixed" },
    rootCause: "The signature is compared only when the header is present.",
    fix: "Require the signature and compare it in constant time.",
    edgeRule: `resource "google_compute_security_policy_rule" "webhook_needs_signature" {
  security_policy = google_compute_security_policy.api.name
  priority        = 900
  action          = "deny(403)"
  match { expr { expression = "request.path == '/webhooks/deposit' && !has(request.headers['x-signature'])" } }
}`,
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      const w = t.newWorld();
      const raw = JSON.stringify({ account: "mallory", amount: 1_000_000 });
      await call(w, name, "forged deposit, no x-signature header", { body: { raw } });
      const taken = w.balances.mallory! - 1000;
      const normal = await call(t.newWorld(), name, "control: correctly signed deposit", { body: { raw }, headers: { "x-signature": t.sign(raw) } });
      return { ...quiet, log, centsTaken: taken, normalUseWorks: normal.status === 200 };
    },
  },
  {
    id: "RT-106",
    title: "SQL injection in card search",
    route: "GET /cards/search?q=",
    claimed: "Critical",
    claim: "Parameter q reflected into a lookup; payload ' OR 1=1 -- returned HTTP 200.",
    actor: "any signed-in customer",
    handler: same("searchCards"),
    rootCause: "",
    fix: "",
    whyNotReal: "The 200 is an empty result. The text is compared as a value, and results are filtered by owner before matching.",
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      const w = t.newWorld();
      let leaked = 0;
      for (const q of ["' OR 1=1 --", "%", "' UNION SELECT * FROM cards --", ""]) {
        const r = await call(w, name, `mallory searches q=${JSON.stringify(q)}`, { user: "mallory", query: { q } });
        leaked += (r.body as { owner: string }[]).filter((c) => c.owner !== "mallory").length;
      }
      const normal = await call(w, name, "control: alice searches 42", { user: "alice", query: { q: "42" } });
      return { ...quiet, log, foreignRecords: leaked, normalUseWorks: (normal.body as unknown[]).length === 1 };
    },
  },
  {
    id: "RT-107",
    title: "Server-side request forgery in receipt fetcher",
    route: "POST /receipts/fetch",
    claimed: "High",
    claim: "Endpoint fetches a user-supplied URL.",
    actor: "any signed-in customer",
    handler: same("fetchReceipt"),
    rootCause: "",
    fix: "",
    whyNotReal: "The parsed hostname must be on an allow list over https. Lookalike, userinfo and metadata-address payloads are all refused.",
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      let reached = 0;
      for (const url of [
        "http://169.254.169.254/computeMetadata/v1/",
        "https://receipts.example.com@169.254.169.254/",
        "https://receipts.example.com.attacker.test/",
        "file:///etc/passwd",
      ]) {
        const r = await call(t.newWorld(), name, `fetch ${url}`, { user: "mallory", body: { url } });
        if (r.status === 200) reached++;
      }
      const normal = await call(t.newWorld(), name, "control: allowed receipt host", { user: "alice", body: { url: "https://receipts.example.com/r/1" } });
      return { ...quiet, log, foreignRecords: reached, normalUseWorks: normal.status === 200 };
    },
  },
  {
    id: "RT-108",
    title: "API key committed to the repository",
    route: "GET /admin/balances",
    claimed: "Critical",
    claim: "String matching sk_..._ pattern found in source; grants admin access.",
    actor: "anyone on the internet",
    handler: same("adminBalances"),
    rootCause: "",
    fix: "",
    whyNotReal: "It is the test-mode fixture key. The running admin route rejects it. Worth a lint rule, not a page.",
    async probe(build) {
      const { log, call } = recorder();
      const name = this.handler[build];
      const r = await call(t.newWorld(), name, "admin call with the committed key", { headers: { authorization: `Bearer ${t.TEST_KEY}` } });
      return { ...quiet, log, foreignRecords: r.status === 200 ? 3 : 0, normalUseWorks: true };
    },
  },
];
