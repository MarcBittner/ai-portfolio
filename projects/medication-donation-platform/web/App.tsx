import { useEffect, useState, type ReactNode } from "react";

import { Check, failedChecks, formatDays, outcomeLabel, outcomeTone, routeLabel } from "./lib";

type Line = {
  id: number;
  line_no: number;
  sku_id: string;
  sku_name: string;
  sku_form: string;
  sku_strength: string;
  controlled: boolean;
  cold_chain: boolean;
  recalled: boolean;
  lot: string;
  expires_on: string;
  days_to_expiry: number;
  quantity: number;
  storage: string;
  cold_chain_validated: boolean;
  screen_outcome: string;
  recert_status: string;
  recertified_by: string;
  recertified_at: string | null;
  recert_note: string;
  checks: Check[];
};

type ScreeningSummary = {
  lines: number;
  pass: number;
  quarantine: number;
  reject: number;
  failed_rules: Record<string, number>;
};

type Donation = {
  id: number;
  reference: string;
  donor_name: string;
  donor_state: string;
  destination_state: string;
  donor_registered: boolean;
  contact_role: string;
  intake_channel: string;
  status: string;
  submitted_at: string;
  screened_at: string | null;
  rule_version: string;
  lines: Line[];
  screening: {
    id: number;
    created_at: string;
    rule_version: string;
    summary: ScreeningSummary;
    results: Array<{ line_id: number; outcome: string }>;
  } | null;
};

type Status = "pass" | "quarantine" | "reject" | "";

type Overview = {
  donations: number;
  intake: number;
  screened: number;
  rejected_donations: number;
  lines_pending_recertification: number;
  lines_available: number;
  units_available: number;
  skus_tracked: number;
  state_rules: number;
  partner_messages: number;
  audit_events: number;
  audit_chain_ok: boolean;
  today: string;
  next_step: string;
};

type Rule = {
  state: string;
  name: string;
  min_shelf_life_days: number;
  accepts_interstate: boolean;
  controlled_allowed: boolean;
  cold_chain_carrier_required: boolean;
  donor_registration_required: boolean;
  profile: string;
};

type Bucket = { key: string; label: string; lines: number; units: number };

type ExpiryReport = {
  today: string;
  skus_total: number;
  lines_total: number;
  units_total: number;
  buckets: Bucket[];
};

type SkuRow = {
  sku_id: string;
  ndc: string;
  name: string;
  form: string;
  strength: string;
  controlled: boolean;
  cold_chain: boolean;
  recalled: boolean;
  on_hand: number;
  nearest_expiry: string | null;
  days_to_expiry: number | null;
  bucket: string;
};

type SkuReport = {
  today: string;
  all: number;
  stocked: number;
  total: number;
  limit: number;
  offset: number;
  items: SkuRow[];
};

type PartnerMessage = {
  id: number;
  partner: string;
  direction: string;
  message_type: string;
  reference: string;
  masked_payload: Record<string, unknown>;
  masked_fields: Array<{ path: string; category: string }>;
  raw_identifier_count: number;
  checks: Check[];
  status: string;
  rejection_reason: string;
  processed_at: string;
};

type AuditEvent = {
  id: number;
  kind: string;
  detail: Record<string, unknown>;
  prev_hash: string;
  hash: string;
  created_at: string;
};

type FormLine = {
  sku_id: string;
  lot: string;
  expires_on: string;
  quantity: number;
  storage: string;
  cold_chain_validated: boolean;
};

type IntakeForm = {
  donor_name: string;
  donor_state: string;
  destination_state: string;
  donor_registered: boolean;
  lines: FormLine[];
};

type RuleEvalResult = {
  state: Rule;
  decision: Status;
  checks: Check[];
};

type Flash = { tone: "ok" | "error"; text: string } | null;

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message = (data as { error?: { message?: string } })?.error?.message ?? `Request failed (${res.status})`;
    throw new Error(message);
  }
  return data as T;
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
}

function Badge({ tone, children }: { tone: string; children: ReactNode }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

function Checks({ checks }: { checks: Check[] }) {
  if (!checks.length) return null;
  return (
    <ul className="checks">
      {checks.map((c) => (
        <li key={c.code} className={c.passed ? "passed" : "failed"}>
          <span className="mark">{c.passed ? "✓" : "✗"}</span>
          <span className="code">{c.code}</span>
          <span className="detail">{c.detail}</span>
        </li>
      ))}
    </ul>
  );
}

function bucketTone(key: string): string {
  if (key === "expired") return "bad";
  if (key === "0_30") return "warn";
  if (key === "31_90") return "warn";
  if (key === "91_180" || key === "181_plus") return "ok";
  return "muted";
}

const PARTNER_TITLES: Record<string, string> = {
  health_system: "Health system · EHR donation manifest",
  pharmacy: "Pharmacy · fulfillment order",
  logistics: "Logistics · shipment temperature log",
};

export function App() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [donations, setDonations] = useState<Donation[]>([]);
  const [rules, setRules] = useState<Rule[]>([]);
  const [expiry, setExpiry] = useState<ExpiryReport | null>(null);
  const [skuReport, setSkuReport] = useState<SkuReport | null>(null);
  const [messages, setMessages] = useState<PartnerMessage[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [chainResult, setChainResult] = useState<{ ok: boolean; events: number; broken_at: number | null } | null>(null);
  const [flash, setFlash] = useState<Flash>(null);
  const [busy, setBusy] = useState<string>("");

  const [form, setForm] = useState<IntakeForm>({
    donor_name: "",
    donor_state: "OH",
    destination_state: "OH",
    donor_registered: true,
    lines: [],
  });
  const [formLoaded, setFormLoaded] = useState(false);

  const [ruleState, setRuleState] = useState("TX");
  const [ruleDays, setRuleDays] = useState(60);
  const [ruleInterstate, setRuleInterstate] = useState(true);
  const [ruleControlled, setRuleControlled] = useState(false);
  const [ruleCold, setRuleCold] = useState(false);
  const [ruleColdValidated, setRuleColdValidated] = useState(true);
  const [ruleRecalled, setRuleRecalled] = useState(false);
  const [ruleRegistered, setRuleRegistered] = useState(true);
  const [ruleQty, setRuleQty] = useState(10);
  const [ruleResult, setRuleResult] = useState<RuleEvalResult | null>(null);
  const [ruleError, setRuleError] = useState("");

  const [recertName, setRecertName] = useState("Dr. Alice Chen, PharmD");
  const [recertRole, setRecertRole] = useState("pharmacist");
  const [recertNote, setRecertNote] = useState("");
  const [recertError, setRecertError] = useState("");

  const [skuSearchDraft, setSkuSearchDraft] = useState("");
  const [skuQuery, setSkuQuery] = useState({ search: "", bucket: "", offset: 0 });

  const say = (tone: "ok" | "error", text: string) => setFlash({ tone, text });

  const refreshAll = async () => {
    const [ov, dn, rx, ex, ms, au] = await Promise.all([
      api<Overview>("/api/overview"),
      api<{ items: Donation[] }>("/api/donations"),
      api<{ items: Rule[] }>("/api/rules"),
      api<ExpiryReport>("/api/inventory/expiry"),
      api<{ messages: PartnerMessage[] }>("/api/partners/messages"),
      api<{ events: AuditEvent[] }>("/api/audit"),
    ]);
    setOverview(ov);
    setDonations(dn.items);
    setRules(rx.items);
    setExpiry(ex);
    setMessages(ms.messages);
    setEvents(au.events);
  };

  const refreshSkus = async (query: { search: string; bucket: string; offset: number }) => {
    const params = new URLSearchParams({ limit: "25", offset: String(query.offset) });
    if (query.search) params.set("search", query.search);
    if (query.bucket) params.set("bucket", query.bucket);
    const report = await api<SkuReport>(`/api/skus?${params.toString()}`);
    setSkuReport(report);
  };

  useEffect(() => {
    void (async () => {
      try {
        await refreshAll();
        const sample = await api<IntakeForm>("/api/sample-donation");
        setForm(sample);
        setFormLoaded(true);
      } catch (e) {
        say("error", (e as Error).message);
      }
    })();
  }, []);

  useEffect(() => {
    void refreshSkus(skuQuery).catch((e) => say("error", (e as Error).message));
  }, [skuQuery]);

  const act = async (name: string, fn: () => Promise<void>) => {
    setBusy(name);
    try {
      await fn();
    } catch (e) {
      say("error", (e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const loadSample = () =>
    act("load-sample", async () => {
      const sample = await api<IntakeForm>("/api/sample-donation");
      setForm(sample);
      setFormLoaded(true);
      say("ok", "Sample donation loaded. Change states or submit it through the portal.");
    });

  const submitDonation = () =>
    act("submit-donation", async () => {
      const res = await post<{ donation: Donation }>("/api/donations", form);
      await refreshAll();
      say("ok", `Submitted ${res.donation.reference} through the portal as structured intake data.`);
    });

  const screenAll = () =>
    act("screen-all", async () => {
      const res = await post<{ screened: number; created: number }>("/api/screen");
      await refreshAll();
      await refreshSkus(skuQuery);
      say("ok", `Screened ${res.screened} intake donation(s); ${res.created} new screening run(s) recorded.`);
    });

  const screenOne = (id: number) =>
    act(`screen-${id}`, async () => {
      const res = await post<{ donation: Donation; created: boolean }>(`/api/donations/${id}/screen`);
      await refreshAll();
      await refreshSkus(skuQuery);
      say("ok", `${res.donation.reference} screened; new run recorded: ${res.created ? "yes" : "no (unchanged input)"}.`);
    });

  const recertify = (donationId: number, lineId: number, decision: "approved" | "rejected") =>
    act(`recert-${lineId}-${decision}`, async () => {
      setRecertError("");
      try {
        await post(`/api/donations/${donationId}/lines/${lineId}/recertify`, {
          pharmacist: recertName,
          role: recertRole,
          decision,
          note: recertNote,
        });
        await refreshAll();
        await refreshSkus(skuQuery);
        say("ok", `Line ${decision} by ${recertName}.`);
      } catch (e) {
        setRecertError((e as Error).message);
        await refreshAll();
      }
    });

  const evaluateRules = () =>
    act("rule-eval", async () => {
      setRuleError("");
      try {
        const res = await post<RuleEvalResult>("/api/rules/evaluate", {
          state: ruleState,
          days_to_expiry: ruleDays,
          interstate: ruleInterstate,
          controlled: ruleControlled,
          cold_chain: ruleCold,
          cold_chain_validated: ruleColdValidated,
          recalled: ruleRecalled,
          donor_registered: ruleRegistered,
          quantity: ruleQty,
        });
        setRuleResult(res);
      } catch (e) {
        setRuleError((e as Error).message);
      }
    });

  const runPartnerSync = () =>
    act("partner-sync", async () => {
      const res = await post<{ processed: number; created: number }>("/api/partners/sync");
      await refreshAll();
      say("ok", `Partner sync processed ${res.processed} message(s); ${res.created} new this run.`);
    });

  const verifyChain = () =>
    act("verify-chain", async () => {
      const res = await api<{ ok: boolean; events: number; broken_at: number | null }>("/api/audit/verify");
      setChainResult(res);
      say(res.ok ? "ok" : "error", res.ok ? `Audit chain valid across ${res.events} events.` : "Audit chain broken.");
    });

  const resetDemo = () =>
    act("reset", async () => {
      await post("/api/reset");
      setChainResult(null);
      setRuleResult(null);
      setRecertError("");
      setRuleError("");
      await refreshAll();
      const sample = await api<IntakeForm>("/api/sample-donation");
      setForm(sample);
      setFormLoaded(true);
      setSkuQuery({ search: "", bucket: "", offset: 0 });
      setSkuSearchDraft("");
      say("ok", "Demo data reset to the seeded state.");
    });

  const selectedRule = rules.find((r) => r.state === ruleState);
  const screenedDonations = donations.filter((d) => d.screening !== null);
  const recertLines = donations.flatMap((d) => d.lines.map((line) => ({ donation: d, line })));
  const skuPageStart = skuReport ? skuReport.offset + 1 : 0;
  const skuPageEnd = skuReport ? Math.min(skuReport.offset + skuReport.limit, skuReport.total) : 0;

  return (
    <>
      <header className="hero">
        <div className="hero-inner">
          <h1>Medication Donation Platform</h1>
          <p>
            Health systems donate unused medications through one platform instead of an email thread. This is a
            Django and PostgreSQL backend with a React front end: structured donation intake, 50-state compliance
            rules, multi-state transfer checks, expiration tracking across thousands of SKUs, pharmacist
            recertification, and PHI-safe health system, pharmacy and logistics integrations.
          </p>
          <div className="hero-meta">
            <span>
              Today: <strong>{overview?.today ?? "…"}</strong>
            </span>
            <span>
              SKUs tracked: <strong>{overview?.skus_tracked ?? "…"}</strong>
            </span>
            <span>
              Jurisdictions: <strong>{overview?.state_rules ?? "…"}</strong>
            </span>
            <button className="secondary small" onClick={resetDemo} disabled={busy === "reset"}>
              {busy === "reset" ? "Resetting…" : "Reset demo data"}
            </button>
          </div>
        </div>
      </header>

      <nav className="nav">
        <div className="nav-inner">
          <a href="#step-1">1. Intake</a>
          <a href="#step-2">2. Compliance screening</a>
          <a href="#step-3">3. Pharmacist recertification</a>
          <a href="#step-4">4. Expiration &amp; SKUs</a>
          <a href="#step-5">5. Partner integrations &amp; PHI</a>
          <a href="#step-6">6. Audit trail</a>
        </div>
      </nav>

      <main className="wrap">
        {flash && <div className={`notice ${flash.tone}`}>{flash.text}</div>}

        <div className="banner">
          <div>
            <div className="subtle">Next step</div>
            <strong>{overview?.next_step ?? "Loading…"}</strong>
          </div>
          <div className="subtle">Every button below calls the live Django API.</div>
        </div>

        <div className="kpis">
          <div className="kpi">
            <div className="label">Intake queue</div>
            <div className="value">{overview?.intake ?? "–"}</div>
            <div className="sub">{overview?.donations ?? 0} donations total</div>
          </div>
          <div className="kpi">
            <div className="label">Awaiting pharmacist</div>
            <div className="value">{overview?.lines_pending_recertification ?? "–"}</div>
            <div className="sub">screened lines to recertify</div>
          </div>
          <div className="kpi">
            <div className="label">Units available</div>
            <div className="value">{overview?.units_available ?? "–"}</div>
            <div className="sub">{overview?.lines_available ?? 0} approved lines</div>
          </div>
          <div className="kpi">
            <div className="label">SKUs tracked</div>
            <div className="value">{overview?.skus_tracked ?? "–"}</div>
            <div className="sub">{overview?.state_rules ?? 0} state rules</div>
          </div>
          <div className="kpi">
            <div className="label">Audit chain</div>
            <div className="value">{overview?.audit_events ?? "–"}</div>
            <div className="sub">{overview?.audit_chain_ok ? "hash chain intact" : "check chain"}</div>
          </div>
        </div>

        <section className="card" id="step-1">
          <h2>1. Donation intake — replaces the email-based process</h2>
          <p className="lede">
            Health systems submit donation offers as structured records from the portal: donor, states, SKU, lot,
            expiration date, quantity and storage. The queue below is the single source of truth that used to live in
            an inbox.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Health system</th>
                  <th>Transfer</th>
                  <th>Lines</th>
                  <th>Status</th>
                  <th>Screen result</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {donations.map((d) => (
                  <tr key={d.id}>
                    <td className="mono">{d.reference}</td>
                    <td>{d.donor_name}</td>
                    <td>
                      {d.donor_state} → {d.destination_state}{" "}
                      <Badge tone={routeLabel(d.donor_state, d.destination_state) === "interstate" ? "warn" : "muted"}>
                        {routeLabel(d.donor_state, d.destination_state)}
                      </Badge>
                    </td>
                    <td>{d.lines.length}</td>
                    <td>
                      <Badge tone={outcomeTone(d.status)}>{d.status}</Badge>
                    </td>
                    <td>
                      {d.screening ? (
                        <span className="subtle">
                          {d.screening.summary.pass} pass · {d.screening.summary.quarantine} quarantine ·{" "}
                          {d.screening.summary.reject} reject
                        </span>
                      ) : (
                        <span className="subtle">not screened yet</span>
                      )}
                    </td>
                    <td>
                      {d.status === "intake" ? (
                        <button className="small" id={`screen-${d.id}`} onClick={() => screenOne(d.id)} disabled={!!busy}>
                          Screen now
                        </button>
                      ) : (
                        <button className="small secondary" onClick={() => screenOne(d.id)} disabled={!!busy}>
                          Re-screen
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3>Submit a donation through the platform</h3>
          <div className="row">
            <label className="field">
              Donor health system
              <input
                type="text"
                id="donor-name"
                value={form.donor_name}
                onChange={(e) => setForm({ ...form, donor_name: e.target.value })}
              />
            </label>
            <label className="field">
              Donor state
              <select
                id="donor-state"
                value={form.donor_state}
                onChange={(e) => setForm({ ...form, donor_state: e.target.value })}
              >
                {rules.map((r) => (
                  <option key={r.state} value={r.state}>
                    {r.state} — {r.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Destination state
              <select
                id="destination-state"
                value={form.destination_state}
                onChange={(e) => setForm({ ...form, destination_state: e.target.value })}
              >
                {rules.map((r) => (
                  <option key={r.state} value={r.state}>
                    {r.state} — {r.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Donor registered in destination state
              <input
                type="checkbox"
                id="donor-registered"
                checked={form.donor_registered}
                onChange={(e) => setForm({ ...form, donor_registered: e.target.checked })}
              />
            </label>
            <button className="secondary" id="load-sample" onClick={loadSample} disabled={!!busy}>
              {formLoaded ? "Reload sample lines" : "Load sample donation"}
            </button>
            <button id="submit-donation" onClick={submitDonation} disabled={!!busy || !form.lines.length}>
              {busy === "submit-donation" ? "Submitting…" : "Submit donation"}
            </button>
          </div>
          {form.lines.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Line</th>
                    <th>SKU</th>
                    <th>Lot</th>
                    <th>Expires</th>
                    <th>Qty</th>
                    <th>Storage</th>
                    <th>Cold chain validated</th>
                  </tr>
                </thead>
                <tbody>
                  {form.lines.map((l, i) => (
                    <tr key={i}>
                      <td>{i + 1}</td>
                      <td className="mono">{l.sku_id}</td>
                      <td className="mono">{l.lot}</td>
                      <td>{l.expires_on}</td>
                      <td>{l.quantity}</td>
                      <td>{l.storage}</td>
                      <td>{l.cold_chain_validated ? "yes" : "no"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="subtle">Press “Load sample donation” to fill three example lines from the SKU catalogue.</p>
          )}
        </section>

        <section className="card" id="step-2">
          <h2>2. Compliance screening — 50-state rules and multi-state transfers</h2>
          <p className="lede">
            Every line is checked against the destination state rule row: minimum shelf life, interstate transfer
            acceptance, controlled substances, recall holds, cold-chain validation, donor registration and quantity
            range. A reject beats a quarantine; a quarantine still needs a pharmacist. Screening is idempotent: the
            same input records nothing new.
          </p>
          <div className="row">
            <button id="screen-all" onClick={screenAll} disabled={!!busy || (overview?.intake ?? 0) === 0}>
              {busy === "screen-all" ? "Screening…" : "Screen all intake donations"}
            </button>
            <span className="subtle">Rule version {screenedDonations[0]?.rule_version ?? "2026.12"}</span>
          </div>

          {screenedDonations.map((d) => (
            <div className="donation" key={d.id}>
              <div className="donation-head">
                <div>
                  <strong>{d.reference}</strong>{" "}
                  <span className="subtle">
                    {d.donor_name} · {d.donor_state} → {d.destination_state} ·{" "}
                    {routeLabel(d.donor_state, d.destination_state)}
                  </span>
                </div>
                <div>
                  {d.screening && (
                    <>
                      <Badge tone="ok">{d.screening.summary.pass} pass</Badge>{" "}
                      <Badge tone="warn">{d.screening.summary.quarantine} quarantine</Badge>{" "}
                      <Badge tone="bad">{d.screening.summary.reject} reject</Badge>{" "}
                      <Badge tone={outcomeTone(d.status)}>{d.status}</Badge>
                    </>
                  )}
                </div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Line</th>
                      <th>SKU</th>
                      <th>Expiry</th>
                      <th>Qty</th>
                      <th>Outcome</th>
                      <th>Failed rules</th>
                      <th>All rule checks</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.lines.map((line) => {
                      const failed = failedChecks(line.checks);
                      return (
                        <tr key={line.id}>
                          <td>{line.line_no}</td>
                          <td>
                            <span className="mono">{line.sku_id}</span>{" "}
                            <span className="subtle">
                              {line.sku_name} {line.sku_strength} {line.sku_form}
                            </span>
                            <div className="subtle">
                              lot {line.lot}
                              {line.controlled ? " · controlled" : ""}
                              {line.cold_chain ? " · cold chain" : ""}
                              {line.recalled ? " · recalled" : ""}
                            </div>
                          </td>
                          <td>
                            {line.expires_on}
                            <div className="subtle">{formatDays(line.days_to_expiry)}</div>
                          </td>
                          <td>{line.quantity}</td>
                          <td>
                            <Badge tone={outcomeTone(line.screen_outcome)}>{outcomeLabel(line.screen_outcome)}</Badge>
                          </td>
                          <td>
                            {failed.length ? (
                              failed.map((c) => (
                                <div key={c.code} className="subtle">
                                  <strong>{c.code}</strong>: {c.detail}
                                </div>
                              ))
                            ) : (
                              <span className="subtle">none</span>
                            )}
                          </td>
                          <td>
                            {line.checks.length ? (
                              <details>
                                <summary>{line.checks.length} checks</summary>
                                <Checks checks={line.checks} />
                              </details>
                            ) : (
                              <span className="subtle">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ))}

          <h3>50-state rule explorer</h3>
          <div className="row">
            <label className="field">
              Destination state
              <select id="rule-state" value={ruleState} onChange={(e) => setRuleState(e.target.value)}>
                {rules.map((r) => (
                  <option key={r.state} value={r.state}>
                    {r.state} — {r.name} ({r.profile})
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Days to expiry
              <input
                type="number"
                id="rule-days"
                value={ruleDays}
                onChange={(e) => setRuleDays(Number(e.target.value))}
              />
            </label>
            <label className="field">
              Quantity
              <input type="number" id="rule-qty" value={ruleQty} onChange={(e) => setRuleQty(Number(e.target.value))} />
            </label>
            <label className="field">
              Interstate
              <input
                type="checkbox"
                id="rule-interstate"
                checked={ruleInterstate}
                onChange={(e) => setRuleInterstate(e.target.checked)}
              />
            </label>
            <label className="field">
              Controlled
              <input
                type="checkbox"
                id="rule-controlled"
                checked={ruleControlled}
                onChange={(e) => setRuleControlled(e.target.checked)}
              />
            </label>
            <label className="field">
              Cold chain
              <input type="checkbox" id="rule-cold" checked={ruleCold} onChange={(e) => setRuleCold(e.target.checked)} />
            </label>
            <label className="field">
              Cold validated
              <input
                type="checkbox"
                id="rule-cold-validated"
                checked={ruleColdValidated}
                onChange={(e) => setRuleColdValidated(e.target.checked)}
              />
            </label>
            <label className="field">
              Recalled
              <input
                type="checkbox"
                id="rule-recalled"
                checked={ruleRecalled}
                onChange={(e) => setRuleRecalled(e.target.checked)}
              />
            </label>
            <label className="field">
              Donor registered
              <input
                type="checkbox"
                id="rule-registered"
                checked={ruleRegistered}
                onChange={(e) => setRuleRegistered(e.target.checked)}
              />
            </label>
            <button id="rule-eval" onClick={evaluateRules} disabled={!!busy}>
              {busy === "rule-eval" ? "Evaluating…" : "Evaluate rules"}
            </button>
          </div>
          {selectedRule && (
            <p className="subtle">
              <strong>
                {selectedRule.state} — {selectedRule.name}
              </strong>{" "}
              · min shelf life {selectedRule.min_shelf_life_days} days · accepts interstate{" "}
              {selectedRule.accepts_interstate ? "yes" : "no"} · accepts controlled{" "}
              {selectedRule.controlled_allowed ? "yes" : "no"} · cold-chain carrier required{" "}
              {selectedRule.cold_chain_carrier_required ? "yes" : "no"} · donor registration required{" "}
              {selectedRule.donor_registration_required ? "yes" : "no"}
            </p>
          )}
          {ruleError && <div className="notice error">{ruleError}</div>}
          {ruleResult && (
            <div className="donation" id="rule-result">
              <div className="donation-head">
                <strong>
                  Decision for {ruleResult.state.state} — {ruleResult.state.name}
                </strong>
                <Badge tone={outcomeTone(ruleResult.decision)}>{outcomeLabel(ruleResult.decision)}</Badge>
              </div>
              <Checks checks={ruleResult.checks} />
            </div>
          )}
          <p className="subtle">The rule table is illustrative demo data, not legal advice.</p>
        </section>

        <section className="card" id="step-3">
          <h2>3. Pharmacist recertification</h2>
          <p className="lede">
            Screened lines wait for a pharmacist to recertify them for safe reuse. The API checks the role: only a
            pharmacist can approve or reject a line, and rule-rejected lines are locked. Try the technician role first
            to see the refusal.
          </p>
          <div className="row">
            <label className="field">
              Pharmacist
              <input type="text" id="recert-name" value={recertName} onChange={(e) => setRecertName(e.target.value)} />
            </label>
            <label className="field">
              Role
              <select id="recert-role" value={recertRole} onChange={(e) => setRecertRole(e.target.value)}>
                <option value="pharmacist">pharmacist</option>
                <option value="technician">technician</option>
                <option value="operations">operations</option>
              </select>
            </label>
            <label className="field">
              Note
              <input type="text" id="recert-note" value={recertNote} onChange={(e) => setRecertNote(e.target.value)} />
            </label>
          </div>
          {recertError && (
            <div className="notice error" id="recert-error">
              {recertError}
            </div>
          )}
          {recertLines.length === 0 && <p className="subtle">Screen the intake queue first.</p>}
          {recertLines.length > 0 && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Donation</th>
                    <th>Line</th>
                    <th>SKU</th>
                    <th>Outcome</th>
                    <th>Failed rules</th>
                    <th>Recertification</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {recertLines.map(({ donation, line }) => {
                    const failed = failedChecks(line.checks);
                    const locked = line.screen_outcome === "reject" || !line.screen_outcome;
                    return (
                      <tr key={line.id}>
                        <td className="mono">{donation.reference}</td>
                        <td>{line.line_no}</td>
                        <td className="mono">{line.sku_id}</td>
                        <td>
                          <Badge tone={outcomeTone(line.screen_outcome)}>{outcomeLabel(line.screen_outcome)}</Badge>
                        </td>
                        <td>
                          {failed.length ? (
                            failed.map((c) => (
                              <div key={c.code} className="subtle">
                                <strong>{c.code}</strong>: {c.detail}
                              </div>
                            ))
                          ) : (
                            <span className="subtle">none</span>
                          )}
                        </td>
                        <td>
                          <Badge tone={outcomeTone(line.recert_status)}>{line.recert_status}</Badge>
                          {line.recertified_by && (
                            <div className="subtle">
                              by {line.recertified_by}
                              {line.recert_note ? ` — ${line.recert_note}` : ""}
                            </div>
                          )}
                        </td>
                        <td>
                          {locked ? (
                            <span className="subtle">{line.screen_outcome === "reject" ? "rule-rejected — locked" : "not screened"}</span>
                          ) : line.recert_status === "pending" ? (
                            <>
                              <button
                                className="small"
                                id={`approve-${line.id}`}
                                onClick={() => recertify(donation.id, line.id, "approved")}
                                disabled={!!busy}
                              >
                                Approve
                              </button>{" "}
                              <button
                                className="small secondary"
                                id={`reject-${line.id}`}
                                onClick={() => recertify(donation.id, line.id, "rejected")}
                                disabled={!!busy}
                              >
                                Reject
                              </button>
                            </>
                          ) : (
                            <span className="subtle">{line.recert_status === "approved" ? "available for redistribution" : "not released"}</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="card" id="step-4">
          <h2>4. Expiration tracking across {expiry?.skus_total ?? overview?.skus_tracked ?? 2000} SKUs</h2>
          <p className="lede">
            Every active donation line (not rule-rejected or pharmacist-rejected) is bucketed by days to expiry, and
            the same calculation rolls up to each SKU in the catalogue. Search and filter across the full catalogue.
          </p>
          <div className="buckets">
            {(expiry?.buckets ?? []).map((b) => (
              <div className="bucket" key={b.key}>
                <div className="label">{b.label}</div>
                <div className="count">{b.lines} lines</div>
                <div className="units">{b.units} units</div>
              </div>
            ))}
          </div>
          {expiry && (
            <p className="subtle">
              {expiry.lines_total} active lines · {expiry.units_total} units · {expiry.skus_total} SKUs in catalogue ·
              as of {expiry.today}
            </p>
          )}
          <div className="row">
            <label className="field">
              Search SKU or drug name
              <input
                type="text"
                id="sku-search"
                value={skuSearchDraft}
                onChange={(e) => setSkuSearchDraft(e.target.value)}
                placeholder="e.g. SKU-0007 or Metformin"
              />
            </label>
            <label className="field">
              Expiry window
              <select
                id="sku-bucket"
                value={skuQuery.bucket}
                onChange={(e) => setSkuQuery({ ...skuQuery, bucket: e.target.value, offset: 0 })}
              >
                <option value="">All windows</option>
                <option value="expired">Expired</option>
                <option value="0_30">0-30 days</option>
                <option value="31_90">31-90 days</option>
                <option value="91_180">91-180 days</option>
                <option value="181_plus">181+ days</option>
                <option value="no_stock">No active stock</option>
              </select>
            </label>
            <button
              id="sku-go"
              onClick={() => setSkuQuery({ ...skuQuery, search: skuSearchDraft.trim(), offset: 0 })}
            >
              Search
            </button>
          </div>
          {skuReport && (
            <>
              <p className="subtle" id="sku-summary">
                Showing {skuReport.total === 0 ? 0 : skuPageStart}–{skuPageEnd} of {skuReport.total} matching SKUs ·{" "}
                {skuReport.stocked} SKUs hold active stock · {skuReport.all} SKUs in catalogue
              </p>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>SKU</th>
                      <th>Drug</th>
                      <th>Flags</th>
                      <th>On hand</th>
                      <th>Nearest expiry</th>
                      <th>Days to expiry</th>
                      <th>Window</th>
                    </tr>
                  </thead>
                  <tbody>
                    {skuReport.items.map((s) => (
                      <tr key={s.sku_id}>
                        <td className="mono">{s.sku_id}</td>
                        <td>
                          {s.name} {s.strength} {s.form}
                        </td>
                        <td className="subtle">
                          {[s.controlled ? "controlled" : "", s.cold_chain ? "cold chain" : "", s.recalled ? "recalled" : ""]
                            .filter(Boolean)
                            .join(" · ") || "—"}
                        </td>
                        <td>{s.on_hand}</td>
                        <td>{s.nearest_expiry ?? "—"}</td>
                        <td>{s.days_to_expiry === null ? "—" : s.days_to_expiry}</td>
                        <td>
                          <Badge tone={bucketTone(s.bucket)}>{s.bucket === "no_stock" ? "no stock" : s.bucket.replace("_", "-")}</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="pager">
                <button
                  className="small secondary"
                  id="sku-prev"
                  onClick={() => setSkuQuery({ ...skuQuery, offset: Math.max(0, skuQuery.offset - 25) })}
                  disabled={skuQuery.offset === 0}
                >
                  Previous 25
                </button>
                <button
                  className="small secondary"
                  id="sku-next"
                  onClick={() => setSkuQuery({ ...skuQuery, offset: skuQuery.offset + 25 })}
                  disabled={skuReport.offset + skuReport.limit >= skuReport.total}
                >
                  Next 25
                </button>
                <span className="subtle">Page size 25</span>
              </div>
            </>
          )}
        </section>

        <section className="card" id="step-5">
          <h2>5. Partner integrations — HIPAA and PHI data handling</h2>
          <p className="lede">
            Three partner messages: a health system EHR donation manifest, a pharmacy fulfillment order and a
            logistics shipment temperature log. Each passes through the PHI gateway before anything is stored: direct
            identifiers are replaced with keyed digests, free text is scrubbed, required operational fields are
            checked and every message writes an audit event. Raw identifiers are used in memory only.
          </p>
          <div className="row">
            <button id="partner-sync" onClick={runPartnerSync} disabled={!!busy}>
              {busy === "partner-sync" ? "Processing…" : "Run partner sync"}
            </button>
            <span className="subtle">
              {messages.length} message(s) processed · {messages.filter((m) => m.status === "accepted").length} accepted ·{" "}
              {messages.filter((m) => m.status === "rejected").length} rejected
            </span>
          </div>
          {messages.length === 0 && <p className="subtle">Press “Run partner sync” to process the three sample messages.</p>}
          <div className="partner-grid">
            {messages.map((m) => (
              <div className="partner" key={m.id} id={`partner-${m.partner}`}>
                <div className="donation-head">
                  <h3>{PARTNER_TITLES[m.partner] ?? m.partner}</h3>
                  <Badge tone={outcomeTone(m.status)}>{m.status}</Badge>
                </div>
                <div className="subtle">
                  <span className="mono">{m.message_type}</span> · ref <span className="mono">{m.reference}</span>
                </div>
                {m.rejection_reason && <div className="notice error">{m.rejection_reason}</div>}
                <div className="subtle" style={{ marginTop: 6 }}>
                  {m.raw_identifier_count} PHI field(s) masked:{" "}
                  {m.masked_fields.map((f) => (
                    <code key={f.path} title={f.category}>
                      {f.path}
                    </code>
                  ))}
                </div>
                <Checks checks={m.checks} />
                <details>
                  <summary>Masked payload (what is stored)</summary>
                  <pre>{JSON.stringify(m.masked_payload, null, 2)}</pre>
                </details>
              </div>
            ))}
          </div>
        </section>

        <section className="card" id="step-6">
          <h2>6. Audit trail</h2>
          <p className="lede">
            Every submission, screening run, recertification, refusal and partner message appends one event to a
            hash-chained audit log. Tampering with any stored event breaks the chain at that entry.
          </p>
          <div className="row">
            <button id="verify-chain" onClick={verifyChain} disabled={!!busy}>
              {busy === "verify-chain" ? "Verifying…" : "Verify hash chain"}
            </button>
            {chainResult && (
              <span className="subtle" id="chain-result">
                <Badge tone={chainResult.ok ? "ok" : "bad"}>{chainResult.ok ? "chain valid" : "chain broken"}</Badge>{" "}
                {chainResult.events} events
                {chainResult.broken_at !== null ? ` · broken at event ${chainResult.broken_at}` : ""}
              </span>
            )}
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Event</th>
                  <th>Detail</th>
                  <th>Hash</th>
                  <th>Previous hash</th>
                </tr>
              </thead>
              <tbody>
                {events.map((e) => (
                  <tr key={e.id}>
                    <td>{e.id}</td>
                    <td className="mono">{e.kind}</td>
                    <td className="mono">{JSON.stringify(e.detail)}</td>
                    <td className="mono" title={e.hash}>
                      {e.hash.slice(0, 10)}…
                    </td>
                    <td className="mono" title={e.prev_hash}>
                      {e.prev_hash.slice(0, 10)}…
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <footer>
          Synthetic demo data · Django · PostgreSQL · React · rule parameters are illustrative, not legal advice.
        </footer>
      </main>
    </>
  );
}
