"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { VEHICLES, findVehicle } from "@/lib/vehicles";
import type { Quote, QuoteInput, LiabilityLimit, Deductible } from "@/lib/quote";
import type { ApplicationView } from "@/lib/application";
import { READINESS_CASES, TEAM_CASES, GUIDED_QUOTE_INPUT, APPLICANT_PRESET, isoDatePlusDays } from "@/lib/cases";
import type { ReadinessResult } from "@/lib/readiness";
import type { TeamResult } from "@/lib/team";

const LIABILITIES: LiabilityLimit[] = ["50/100", "100/300", "250/500"];
const DEDUCTIBLES: Deductible[] = [250, 500, 1000, 2500];
const PLANS = [
  { value: "pay-in-full", label: "Pay in full" },
  { value: "monthly-6", label: "6 monthly payments" },
] as const;

type Tab = "quote" | "readiness" | "team";
type Plan = "pay-in-full" | "monthly-6";

type IdentityState = {
  claims: { sub: string; email: string; name: string; exp: number; scope: string };
  steps: { step: string; detail: string; ok: boolean }[];
  checks: { name: string; ok: boolean; detail: string }[];
  idToken: string;
};

type Policy = {
  policyNumber: string;
  applicationId: string;
  insuredName: string;
  maskedEmail: string;
  vehicle: string;
  agreedValue: number;
  annualPremium: number;
  policyFee: number;
  totalDue: number;
  plan: Plan;
  status: string;
  effectiveDate: string;
  boundAt: string;
  payments: { number: number; dueDate: string; amount: number }[];
  audit: { seq: number; at: string; event: string; detail: string; hash: string }[];
};

type Narration = { text: string; source: string };

const money = (n: number) => "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

async function post<T>(url: string, body: unknown): Promise<{ ok: boolean; status: number; data: T & { error?: string; errors?: string[] } }> {
  try {
    const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({}));
    return { ok: r.ok, status: r.status, data };
  } catch {
    return { ok: false, status: 0, data: { error: "network error" } as T & { error?: string } };
  }
}

const INITIAL_QUOTE_INPUT: QuoteInput = {
  vehicleId: "1969-camaro-ss",
  agreedValue: 68000,
  annualMiles: 2500,
  garaged: true,
  driverAge: 47,
  yearsLicensed: 29,
  cleanRecord: true,
  priorInsurance: true,
  liability: "100/300",
  deductible: 500,
};

export default function Workbench() {
  const [tab, setTab] = useState<Tab>("quote");

  // Quote and purchase flow
  const [vehicleId, setVehicleId] = useState(INITIAL_QUOTE_INPUT.vehicleId);
  const [agreedValue, setAgreedValue] = useState(String(INITIAL_QUOTE_INPUT.agreedValue));
  const [annualMiles, setAnnualMiles] = useState(String(INITIAL_QUOTE_INPUT.annualMiles));
  const [garaged, setGaraged] = useState(INITIAL_QUOTE_INPUT.garaged);
  const [driverAge, setDriverAge] = useState(String(INITIAL_QUOTE_INPUT.driverAge));
  const [yearsLicensed, setYearsLicensed] = useState(String(INITIAL_QUOTE_INPUT.yearsLicensed));
  const [cleanRecord, setCleanRecord] = useState(INITIAL_QUOTE_INPUT.cleanRecord);
  const [priorInsurance, setPriorInsurance] = useState(INITIAL_QUOTE_INPUT.priorInsurance);
  const [liability, setLiability] = useState<LiabilityLimit>(INITIAL_QUOTE_INPUT.liability);
  const [deductible, setDeductible] = useState<Deductible>(INITIAL_QUOTE_INPUT.deductible);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [quoteErrors, setQuoteErrors] = useState<string[]>([]);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [zip, setZip] = useState("");
  const [effectiveDate, setEffectiveDate] = useState("");
  const [lienholder, setLienholder] = useState("");
  const [identity, setIdentity] = useState<IdentityState | null>(null);
  const [application, setApplication] = useState<ApplicationView | null>(null);
  const [plan, setPlan] = useState<Plan>("pay-in-full");
  const [signatureName, setSignatureName] = useState("");
  const [consent, setConsent] = useState(false);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [replayed, setReplayed] = useState(false);
  const [gqlResult, setGqlResult] = useState<unknown>(null);
  const [flowMsg, setFlowMsg] = useState("");
  const idemRef = useRef<string>("");

  // Readiness review
  const [rText, setRText] = useState(() => JSON.stringify(READINESS_CASES[0].facts, null, 2));
  const [rResult, setRResult] = useState<ReadinessResult | null>(null);
  const [rNarration, setRNarration] = useState<Narration | null>(null);
  const [rPending, setRPending] = useState(false);
  const [rError, setRError] = useState("");
  const [askModel, setAskModel] = useState(false);

  // Team plan
  const [tText, setTText] = useState(() => JSON.stringify(TEAM_CASES[0].facts, null, 2));
  const [tResult, setTResult] = useState<TeamResult | null>(null);
  const [tError, setTError] = useState("");

  const currentInput = (): QuoteInput => ({
    vehicleId,
    agreedValue: Number(agreedValue),
    annualMiles: Number(annualMiles),
    garaged,
    driverAge: Number(driverAge),
    yearsLicensed: Number(yearsLicensed),
    cleanRecord,
    priorInsurance,
    liability,
    deductible: Number(deductible) as Deductible,
  });

  const fillForm = (input: QuoteInput) => {
    setVehicleId(input.vehicleId);
    setAgreedValue(String(input.agreedValue));
    setAnnualMiles(String(input.annualMiles));
    setGaraged(input.garaged);
    setDriverAge(String(input.driverAge));
    setYearsLicensed(String(input.yearsLicensed));
    setCleanRecord(input.cleanRecord);
    setPriorInsurance(input.priorInsurance);
    setLiability(input.liability);
    setDeductible(input.deductible);
  };

  const doQuote = useCallback(async (input: QuoteInput, syncForm = true) => {
    if (syncForm) fillForm(input);
    const res = await post<{ quote: Quote }>("/api/quote", { input });
    if (res.ok) {
      setQuote(res.data.quote);
      setQuoteErrors([]);
    } else {
      setQuoteErrors(res.data.errors ?? [res.data.error ?? "quote failed"]);
    }
  }, []);

  const runReadiness = useCallback(async (text: string, ask: boolean) => {
    let facts: unknown;
    try {
      facts = JSON.parse(text);
    } catch (e) {
      setRError("JSON could not be parsed: " + (e as Error).message);
      return;
    }
    setRError("");
    setRResult(null);
    setRNarration(null);
    setRPending(true);
    if (ask) {
      const res = await post<{ review: ReadinessResult; narration: Narration }>("/api/readiness/explain", { facts });
      setRPending(false);
      if (res.ok) {
        setRResult(res.data.review);
        setRNarration(res.data.narration);
      } else setRError(res.data.error ?? "the check failed");
    } else {
      const res = await post<{ review: ReadinessResult }>("/api/readiness", { facts });
      setRPending(false);
      if (res.ok) {
        setRResult(res.data.review);
        setRNarration(null);
      } else setRError(res.data.error ?? "the check failed");
    }
  }, []);

  const runTeam = useCallback(async (text: string) => {
    let facts: unknown;
    try {
      facts = JSON.parse(text);
    } catch (e) {
      setTError("JSON could not be parsed: " + (e as Error).message);
      return;
    }
    setTError("");
    setTResult(null);
    const res = await post<{ review: TeamResult }>("/api/team-plan", { facts });
    if (res.ok) setTResult(res.data.review);
    else setTError(res.data.error ?? "the plan check failed");
  }, []);

  useEffect(() => {
    // First screen: a live quote, the applicant preset, and the two manager checks already run.
    void doQuote(INITIAL_QUOTE_INPUT, false);
    setFullName((v) => v || APPLICANT_PRESET.fullName);
    setEmail((v) => v || APPLICANT_PRESET.email);
    setPhone((v) => v || APPLICANT_PRESET.phone);
    setZip((v) => v || APPLICANT_PRESET.garagingZip);
    setEffectiveDate((v) => v || isoDatePlusDays(14));
    void runReadiness(JSON.stringify(READINESS_CASES[0].facts), false);
    void runTeam(JSON.stringify(TEAM_CASES[0].facts));
  }, [doQuote, runReadiness, runTeam]);

  const chooseVehicle = (id: string) => {
    setVehicleId(id);
    const v = findVehicle(id);
    if (v) {
      setAgreedValue(String(v.defaultValue));
      setAnnualMiles(String(v.defaultAnnualMiles));
    }
  };

  const applicantValues = () => ({
    fullName: fullName.trim() || APPLICANT_PRESET.fullName,
    email: (email.trim() || APPLICANT_PRESET.email).toLowerCase(),
    phone: phone.trim() || APPLICANT_PRESET.phone,
    garagingZip: zip.trim() || APPLICANT_PRESET.garagingZip,
    effectiveDate: effectiveDate || isoDatePlusDays(14),
    lienholder: lienholder.trim(),
  });

  const doIdentity = async () => {
    setFlowMsg("");
    const a = applicantValues();
    setFullName(a.fullName);
    setEmail(a.email);
    setPhone(a.phone);
    setZip(a.garagingZip);
    if (!effectiveDate) setEffectiveDate(a.effectiveDate);
    const res = await post<IdentityState>("/api/identity/verify", { email: a.email, name: a.fullName });
    if (res.ok) {
      setIdentity({ claims: res.data.claims, steps: res.data.steps, checks: res.data.checks, idToken: res.data.idToken });
      setApplication(null);
      setPolicy(null);
      setGqlResult(null);
    } else {
      setIdentity(null);
      setFlowMsg(res.data.errors?.join("; ") ?? res.data.error ?? "identity verification failed");
    }
  };

  const doApplication = async () => {
    setFlowMsg("");
    if (!identity) {
      setFlowMsg("Verify identity first (step 2).");
      return;
    }
    const a = applicantValues();
    const res = await post<{ application: ApplicationView }>("/api/application", { quoteInput: currentInput(), applicant: a, idToken: identity.idToken });
    if (res.ok) {
      setApplication(res.data.application);
      setPolicy(null);
      setGqlResult(null);
      setReplayed(false);
      idemRef.current = `idem-${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36)}`;
      if (res.data.application.quote) setQuote(res.data.application.quote);
    } else {
      setFlowMsg([res.data.error ?? "application failed", ...(res.data.errors ?? [])].join(": "));
    }
  };

  const bind = async (sig: string, chosenPlan: Plan, consented: boolean) => {
    setFlowMsg("");
    if (!application) {
      setFlowMsg("Submit the application first (step 3).");
      return;
    }
    const challenge = await post<{ csrfToken: string }>("/api/purchase/challenge", { applicationId: application.applicationId });
    if (!challenge.ok) {
      setFlowMsg(challenge.data.error ?? "could not get a purchase token");
      return;
    }
    const res = await post<{ policy: Policy; replayed: boolean }>("/api/purchase", {
      applicationId: application.applicationId,
      csrfToken: challenge.data.csrfToken,
      idempotencyKey: idemRef.current || "idem-fallback-0001",
      signatureName: sig,
      plan: chosenPlan,
      consent: consented,
    });
    if (res.ok) {
      setPolicy(res.data.policy);
      setReplayed(res.data.replayed);
      setGqlResult(null);
    } else {
      setFlowMsg(res.data.error ?? "purchase failed");
    }
  };

  const doBind = async () => {
    await bind(signatureName.trim() || applicantValues().fullName, plan, consent);
  };

  const doGraphQL = async () => {
    setFlowMsg("");
    if (!policy) {
      setFlowMsg("Bind a policy first (step 4).");
      return;
    }
    const query = `query Policy($number: ID!) {
  policy(policyNumber: $number) {
    policyNumber applicationId insuredName maskedEmail vehicle
    agreedValue annualPremium totalDue plan planLabel status effectiveDate boundAt
    payments { number dueDate amount }
  }
}`;
    const res = await post<{ data: unknown; errors?: string[] }>("/api/graphql", { query, variables: { number: policy.policyNumber } });
    if (res.ok) setGqlResult(res.data);
    else setFlowMsg(res.data.error ?? "GraphQL query failed");
  };

  // Guided path
  const guidedQuote = async () => {
    setTab("quote");
    await doQuote(GUIDED_QUOTE_INPUT);
  };
  const guidedIdentity = async () => {
    setTab("quote");
    await doIdentity();
  };
  const guidedApplication = async () => {
    setTab("quote");
    await doApplication();
  };
  const guidedBind = async () => {
    setTab("quote");
    const sig = applicantValues().fullName;
    setSignatureName(sig);
    setConsent(true);
    setPlan("pay-in-full");
    await bind(sig, "pay-in-full", true);
  };
  const guidedGraphQL = async () => {
    setTab("quote");
    await doGraphQL();
  };
  const guidedReadiness = async () => {
    setTab("readiness");
    const c = READINESS_CASES.find((x) => x.key === "no-rollback") ?? READINESS_CASES[0];
    const text = JSON.stringify(c.facts, null, 2);
    setRText(text);
    setAskModel(true);
    await runReadiness(text, true);
  };
  const guidedTeam = async () => {
    setTab("team");
    const c = TEAM_CASES.find((x) => x.key === "over-allocated") ?? TEAM_CASES[0];
    const text = JSON.stringify(c.facts, null, 2);
    setTText(text);
    await runTeam(text);
  };

  const applyReadinessCase = async (key: string) => {
    const c = READINESS_CASES.find((x) => x.key === key);
    if (!c) return;
    const text = JSON.stringify(c.facts, null, 2);
    setRText(text);
    await runReadiness(text, askModel);
  };

  const applyTeamCase = async (key: string) => {
    const c = TEAM_CASES.find((x) => x.key === key);
    if (!c) return;
    const text = JSON.stringify(c.facts, null, 2);
    setTText(text);
    await runTeam(text);
  };

  return (
    <>
      <div className="tryit">
        <span className="tryit-k">Try this (about 3 minutes)</span>
        <button data-testid="guided-1" onClick={guidedQuote}>1. Quote a 1994 Porsche 911</button>
        <button data-testid="guided-2" onClick={guidedIdentity}>2. Verify identity (OIDC)</button>
        <button data-testid="guided-3" onClick={guidedApplication}>3. Submit application</button>
        <button data-testid="guided-4" onClick={guidedBind}>4. Sign and bind policy</button>
        <button data-testid="guided-5" onClick={guidedGraphQL}>5. Query the policy via GraphQL</button>
        <button data-testid="guided-6" onClick={guidedReadiness}>6. Readiness: no rollback plan (+ model)</button>
        <button data-testid="guided-7" onClick={guidedTeam}>7. Team plan: over-allocated quarter</button>
        <p className="tryit-look">
          Click in order. Step 6 sends the failing rules to the shared model and labels which tier answered; a reply that
          cites a rule that did not fail is rejected and the template is shown instead.
        </p>
      </div>

      <div className="tabs" role="tablist">
        <button className={"tab" + (tab === "quote" ? " on" : "")} role="tab" aria-selected={tab === "quote"} data-testid="tab-quote" onClick={() => setTab("quote")}>
          Quote, application and purchase
        </button>
        <button className={"tab" + (tab === "readiness" ? " on" : "")} role="tab" aria-selected={tab === "readiness"} data-testid="tab-readiness" onClick={() => setTab("readiness")}>
          Change readiness review
        </button>
        <button className={"tab" + (tab === "team" ? " on" : "")} role="tab" aria-selected={tab === "team"} data-testid="tab-team" onClick={() => setTab("team")}>
          Team health and quarterly plan
        </button>
      </div>

      <main>
        {tab === "quote" && (
          <>
            <section className="card">
              <h2>1. Quote a collector vehicle</h2>
              <p className="sub">
                Rates are computed in code from published factors; every step is shown. The API is <span className="mono">POST /api/quote</span> (also
                exposed as the GraphQL <span className="mono">quote</span> query).
              </p>
              <div className="form">
                <label className="field">
                  Vehicle
                  <select data-testid="vehicle" value={vehicleId} onChange={(e) => chooseVehicle(e.target.value)}>
                    {VEHICLES.map((v) => (
                      <option key={v.id} value={v.id}>{v.label}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  Agreed value (USD)
                  <input data-testid="agreed-value" type="number" min={1000} max={500000} value={agreedValue} onChange={(e) => setAgreedValue(e.target.value)} />
                </label>
                <label className="field">
                  Annual miles
                  <input type="number" min={0} max={25000} value={annualMiles} onChange={(e) => setAnnualMiles(e.target.value)} />
                </label>
                <label className="field">
                  Driver age
                  <input type="number" min={16} max={100} value={driverAge} onChange={(e) => setDriverAge(e.target.value)} />
                </label>
                <label className="field">
                  Years licensed
                  <input type="number" min={0} max={80} value={yearsLicensed} onChange={(e) => setYearsLicensed(e.target.value)} />
                </label>
                <label className="field">
                  Liability limits
                  <select value={liability} onChange={(e) => setLiability(e.target.value as LiabilityLimit)}>
                    {LIABILITIES.map((l) => (
                      <option key={l} value={l}>{l}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  Deductible (USD)
                  <select value={deductible} onChange={(e) => setDeductible(Number(e.target.value) as Deductible)}>
                    {DEDUCTIBLES.map((d) => (
                      <option key={d} value={d}>{d}</option>
                    ))}
                  </select>
                </label>
                <label className="chk"><input type="checkbox" checked={garaged} onChange={(e) => setGaraged(e.target.checked)} /> Garaged at a private residence</label>
                <label className="chk"><input type="checkbox" checked={cleanRecord} onChange={(e) => setCleanRecord(e.target.checked)} /> Clean driving record</label>
                <label className="chk"><input type="checkbox" checked={priorInsurance} onChange={(e) => setPriorInsurance(e.target.checked)} /> Prior insurance</label>
              </div>
              <div className="row">
                <button className="pri" data-testid="requote" onClick={() => doQuote(currentInput(), false)}>Re-quote</button>
              </div>
              {quoteErrors.length > 0 && <p className="err" data-testid="quote-errors">{quoteErrors.join("; ")}</p>}
              {quote && (
                <div data-testid="quote-result">
                  <h3>Quote {quote.quoteId}: {quote.vehicleLabel}</h3>
                  <p>
                    <span className="big" data-testid="quote-total">{money(quote.totalDue)}</span>{" "}
                    <span className="small">due today = annual premium {money(quote.annualPremium)} + policy fee {money(quote.policyFee)}</span>
                  </p>
                  <table>
                    <thead>
                      <tr><th>Rule</th><th>Factor applied</th><th className="num">Multiplier</th><th className="num">Running premium</th></tr>
                    </thead>
                    <tbody>
                      {quote.steps.map((s, i) => (
                        <tr key={i}>
                          <td className="mono">{s.rule}</td>
                          <td>{s.label}</td>
                          <td className="num">{s.multiplier.toFixed(2)}x</td>
                          <td className="num">{money(s.amount)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <div className="grid2">
              <section className="card">
                <h2>2. Application and identity</h2>
                <p className="sub">
                  Identity is a simulated OpenID Connect authorization-code flow with PKCE (S256), in one round trip. No real identity
                  provider or account is contacted.
                </p>
                <div className="form">
                  <label className="field">Full name<input type="text" data-testid="applicant-name" value={fullName} onChange={(e) => setFullName(e.target.value)} /></label>
                  <label className="field">Email<input type="email" data-testid="applicant-email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
                  <label className="field">Phone<input type="text" value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
                  <label className="field">Garaging ZIP<input type="text" value={zip} onChange={(e) => setZip(e.target.value)} /></label>
                  <label className="field">Effective date<input type="text" value={effectiveDate} onChange={(e) => setEffectiveDate(e.target.value)} /></label>
                  <label className="field">Lienholder (optional)<input type="text" value={lienholder} onChange={(e) => setLienholder(e.target.value)} /></label>
                </div>
                <div className="row">
                  <button data-testid="verify-identity" onClick={doIdentity}>Verify identity (OIDC + PKCE)</button>
                  <button className="pri" data-testid="submit-application" onClick={doApplication}>Submit application</button>
                </div>
                {flowMsg && <p className="msg" data-testid="flow-msg">{flowMsg}</p>}
                {identity && (
                  <div data-testid="identity-result">
                    <h3>ID token verified</h3>
                    <dl className="kv">
                      <dt>Subject</dt><dd className="mono">{identity.claims.sub}</dd>
                      <dt>Email</dt><dd>{identity.claims.email} (verified)</dd>
                      <dt>Scope</dt><dd className="mono">{identity.claims.scope}</dd>
                      <dt>Expires</dt><dd>{new Date(identity.claims.exp * 1000).toISOString().slice(11, 19)} UTC (5-minute token)</dd>
                    </dl>
                    <h3>Checks</h3>
                    <ul className="small">
                      {identity.checks.map((c) => (
                        <li key={c.name}><span className={c.ok ? "ok" : "bad"}>{c.ok ? "PASS" : "FAIL"}</span> {c.name}: {c.detail}</li>
                      ))}
                      {identity.steps.map((s) => (
                        <li key={s.step}><span className={s.ok ? "ok" : "bad"}>{s.ok ? "OK" : "FAIL"}</span> {s.step}: {s.detail}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {application && (
                  <div data-testid="application-result">
                    <h3>Application received</h3>
                    <dl className="kv">
                      <dt>Application</dt><dd className="mono" data-testid="application-id">{application.applicationId}</dd>
                      <dt>Status</dt><dd>{application.status}</dd>
                      <dt>Rate locked</dt><dd>{money(application.quote.totalDue)} until {application.rateLockUntil.slice(0, 10)}</dd>
                      <dt>Identity</dt><dd className="mono">{application.identity.sub}</dd>
                    </dl>
                  </div>
                )}
              </section>

              <section className="card">
                <h2>3. Purchase and bind</h2>
                <p className="sub">
                  Binding is <span className="mono">POST /api/purchase</span>: it needs a one-time CSRF token from{" "}
                  <span className="mono">/api/purchase/challenge</span>, an idempotency key (a retry returns the same policy) and a signature
                  that matches the applicant. Payment is simulated; no card is charged.
                </p>
                <div className="form">
                  <label className="field">
                    Payment plan
                    <select value={plan} onChange={(e) => setPlan(e.target.value as Plan)}>
                      {PLANS.map((p) => (
                        <option key={p.value} value={p.value}>{p.label}</option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    Type your full name to sign
                    <input type="text" data-testid="signature" value={signatureName} onChange={(e) => setSignatureName(e.target.value)} />
                  </label>
                </div>
                <div className="row">
                  <label className="chk">
                    <input type="checkbox" data-testid="consent" checked={consent} onChange={(e) => setConsent(e.target.checked)} /> I confirm the information is accurate and agree to the policy terms
                  </label>
                  <button className="pri" data-testid="bind-policy" onClick={doBind}>Sign and bind policy</button>
                </div>
                {policy && (
                  <div data-testid="policy-result">
                    <h3>Policy {policy.policyNumber} {replayed ? "(idempotent replay)" : "bound"}</h3>
                    <dl className="kv">
                      <dt>Policy</dt><dd className="mono" data-testid="policy-number">{policy.policyNumber}</dd>
                      <dt>Insured</dt><dd>{policy.insuredName} ({policy.maskedEmail})</dd>
                      <dt>Vehicle</dt><dd>{policy.vehicle} at {money(policy.agreedValue)} agreed value</dd>
                      <dt>Total</dt><dd>{money(policy.totalDue)} on {policy.plan === "pay-in-full" ? "pay in full" : "6 monthly payments"}</dd>
                      <dt>Effective</dt><dd>{policy.effectiveDate}</dd>
                    </dl>
                    <h3>Payments</h3>
                    <table>
                      <thead><tr><th>#</th><th>Due date</th><th className="num">Amount</th></tr></thead>
                      <tbody>
                        {policy.payments.map((p) => (
                          <tr key={p.number}><td>{p.number}</td><td>{p.dueDate}</td><td className="num">{money(p.amount)}</td></tr>
                        ))}
                      </tbody>
                    </table>
                    <h3>Audit trail</h3>
                    <ul className="small">
                      {policy.audit.map((e) => (
                        <li key={e.seq}><span className="mono">{e.at.slice(11, 19)}</span> {e.event}: {e.detail} <span className="mono">hash {e.hash.slice(0, 12)}</span></li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>
            </div>

            <section className="card">
              <h2>4. The same policy through the GraphQL API</h2>
              <p className="sub">
                <span className="mono">POST /api/graphql</span> serves the same quote engine and policy store as the REST endpoints:{" "}
                <span className="mono">vehicles</span>, <span className="mono">quote(input)</span>, <span className="mono">policies</span> and{" "}
                <span className="mono">policy(policyNumber)</span>.
              </p>
              <div className="row">
                <button className="pri" data-testid="gql-query" onClick={doGraphQL}>Query the policy via GraphQL</button>
              </div>
              {gqlResult !== null && (
                <pre className="out mono" data-testid="gql-result">{JSON.stringify(gqlResult, null, 2)}</pre>
              )}
            </section>
          </>
        )}

        {tab === "readiness" && (
          <section className="card">
            <h2>Change readiness review</h2>
            <p className="sub">
              A proposed change to the quote and purchase service is checked against 27 written rules across code quality, operational
              readiness, observability, security (OAuth2/OIDC, CSRF, encryption) and container deployment. Code decides the verdict; a
              missing fact asks for evidence instead of guessing.
            </p>
            <div className="row">
              {READINESS_CASES.map((c) => (
                <button key={c.key} data-testid={`readiness-case-${c.key}`} onClick={() => applyReadinessCase(c.key)}>{c.label}</button>
              ))}
            </div>
            <h3>Change facts (edit and re-run)</h3>
            <textarea rows={18} data-testid="readiness-json" value={rText} onChange={(e) => setRText(e.target.value)} spellCheck={false} />
            <div className="row">
              <button className="pri" data-testid="run-readiness" onClick={() => runReadiness(rText, askModel)}>Run the check</button>
              <label className="chk">
                <input type="checkbox" data-testid="ask-model" checked={askModel} onChange={(e) => setAskModel(e.target.checked)} /> also ask the shared free model to explain failing rules
              </label>
            </div>
            {rError && <p className="err">{rError}</p>}
            {rPending && <p className="small" data-testid="readiness-pending">Running the check{askModel ? " and waiting for the shared model" : ""}…</p>}
            {rResult && (
              <div data-testid="readiness-result">
                <h3>
                  Verdict: <span className={"badge " + rResult.verdict} data-testid="readiness-verdict">{rResult.verdict}</span>{" "}
                  <span className="small">{rResult.changeId}: {rResult.title} — {rResult.counts.pass} pass, {rResult.counts.fail} fail, {rResult.counts.missing} missing</span>
                </h3>
                {rNarration && (
                  <div className="note">
                    <span data-testid="readiness-narration">{rNarration.text}</span>
                    <div className="small" data-testid="readiness-source">Source: {rNarration.source}</div>
                  </div>
                )}
                {[...rResult.failed, ...rResult.missing, ...rResult.passed].map((r) => (
                  <div key={r.id} className="small" style={{ padding: "2px 0" }}>
                    <span className={"badge " + r.status}>{r.status.toUpperCase()}</span>{" "}
                    <span className="mono">{r.id}</span> <strong>{r.title}</strong> <span className="small">({r.area})</span> — {r.detail}
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {tab === "team" && (
          <section className="card">
            <h2>Team health and quarterly plan</h2>
            <p className="sub">
              One engineering manager&apos;s quarterly plan: hiring and onboarding, coaching cadence and growth plans, team-health and
              on-call load, and a capacity split that protects learning time and technical improvements alongside new features. Rules
              decide ON-TRACK, REVISE or NEEDS-INFO.
            </p>
            <div className="row">
              {TEAM_CASES.map((c) => (
                <button key={c.key} data-testid={`team-case-${c.key}`} onClick={() => applyTeamCase(c.key)}>{c.label}</button>
              ))}
            </div>
            <h3>Team and plan facts (edit and re-run)</h3>
            <textarea rows={20} data-testid="team-json" value={tText} onChange={(e) => setTText(e.target.value)} spellCheck={false} />
            <div className="row">
              <button className="pri" data-testid="run-team" onClick={() => runTeam(tText)}>Run the plan check</button>
            </div>
            {tError && <p className="err">{tError}</p>}
            {tResult && (
              <div data-testid="team-result">
                <h3>
                  Verdict: <span className={"badge " + tResult.verdict} data-testid="team-verdict">{tResult.verdict}</span>{" "}
                  <span className="small">{tResult.quarter} — {tResult.counts.pass} pass, {tResult.counts.fail} fail, {tResult.counts.missing} missing</span>
                </h3>
                {[...tResult.failed, ...tResult.missing, ...tResult.passed].map((r) => (
                  <div key={r.id} className="small" style={{ padding: "2px 0" }}>
                    <span className={"badge " + r.status}>{r.status.toUpperCase()}</span>{" "}
                    <span className="mono">{r.id}</span> <strong>{r.title}</strong> <span className="small">({r.area})</span> — {r.detail}
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </main>
    </>
  );
}
