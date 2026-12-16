import { useCallback, useEffect, useState } from 'react';
import { gql, sid } from './api';
import { STATES, armNote, clock, consentNeededFirst, money, newKey, pageCount, pageOf, rangeLabel, sigLine, stateIndex } from './lib';

type Reason = { code: string; text: string };
type Patient = { id: string; name: string; age: number; sex: string; reasons: Reason[]; consentedAt: string | null; orderId: string | null };
type Lab = { code: string; name: string; panel: string; turnaroundDays: number; priceCents: number };
type Ev = { at: string; to: string; note: string };
type Order = {
  id: string; patientId: string; patientName: string; labCode: string; status: string; idempotencyKey: string;
  labRef: string | null; attempts: number; lastError: string | null; outboxStatus: string; ageDays: number; events: Ev[];
};
type LabResult = { id: string; externalId: string; labCode: string; orderId: string | null; matched: boolean; summary: string; suggestedOrderId: string | null; patientHint: string | null };

const ORDER_FIELDS = 'id patientId patientName labCode status idempotencyKey labRef attempts lastError outboxStatus ageDays events { at to note }';
const TRIAGE_PAGE = 8;
const ORDERS_PAGE = 5;
const EHR_PAGE = 5;
const FOOTER = 'Independent portfolio demo built for Nest Genomics; not affiliated with Nest Genomics and not their product.';

type Tab = 'triage' | 'order' | 'results';

function Pager({ page, total, size, onPage }: { page: number; total: number; size: number; onPage: (p: number) => void }) {
  const last = pageCount(total, size) - 1;
  return (
    <div className="pager">
      <button disabled={page <= 0} onClick={() => onPage(page - 1)}>Previous</button>
      <span className="muted">{rangeLabel(page, total, size)}</span>
      <button disabled={page >= last} onClick={() => onPage(page + 1)}>Next</button>
    </div>
  );
}

function Steps({ status }: { status: string }) {
  const at = stateIndex(status);
  return (
    <span className="steps">
      {STATES.map((s, i) => (
        <span key={s} className={i < at ? 'step done' : i === at ? 'step now' : 'step'}>{s}</span>
      ))}
    </span>
  );
}

function Triage({ onOrder }: { onOrder: (id: string) => void }) {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [sel, setSel] = useState<string | null>(null);
  const [seen, setSeen] = useState(false);
  const [signer, setSigner] = useState('');
  const [msg, setMsg] = useState('');
  const [page, setPage] = useState(0);

  const load = useCallback(async () => {
    const d = await gql<{ patients: Patient[] }>('{ patients { id name age sex consentedAt orderId reasons { code text } } }');
    setPatients(d.patients);
  }, []);
  useEffect(() => { void load(); }, [load]);

  const p = patients.find((x) => x.id === sel);
  const record = async () => {
    if (!p) return;
    try {
      await gql('mutation($p: ID!, $s: String!) { recordConsent(patientId: $p, educationViewed: true, signedBy: $s) { id } }', { p: p.id, s: signer });
      setMsg(`Consent recorded for ${p.name}. Ordering is now enabled.`);
      setSeen(false);
      await load();
    } catch (e) {
      setMsg((e as Error).message);
    }
  };

  return (
    <div className="grid2">
      <section className="card" data-t="worklist">
        <h2>Triage worklist <small>{patients.length} patients, all synthetic</small></h2>
        <p className="note">
          Flags come from the Rules engine (no model). The criteria are illustrative, invented for this demo and not clinical guidance.
        </p>
        <p className="note">Patients who still need consent are listed first.</p>
        <div>
          <table>
            <thead><tr><th>Patient</th><th>Why flagged</th><th>Consent</th><th /></tr></thead>
            <tbody>
              {pageOf(consentNeededFirst(patients), page, TRIAGE_PAGE).map((x) => (
                <tr key={x.id} data-patient={x.id} data-unconsented={x.consentedAt ? undefined : ''} className={x.id === sel ? 'sel' : ''}
                  onClick={() => { setSel(x.id); setSeen(false); setSigner(''); setMsg(''); }}>
                  <td>{x.name}<br /><span className="muted">{x.id}, {x.age}{x.sex}</span></td>
                  <td>{x.reasons.map((r) => <div key={r.code}><b>{r.code}</b> {r.text}</div>)}</td>
                  <td>{x.consentedAt ? <span className="ok">recorded</span> : <span className="warn">needed</span>}</td>
                  <td>
                    <button disabled={!x.consentedAt} title={x.consentedAt ? 'Open the order desk' : 'Record consent first'}
                      onClick={(e) => { e.stopPropagation(); onOrder(x.id); }}>Order</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pager page={page} total={patients.length} size={TRIAGE_PAGE} onPage={setPage} />
      </section>
      <section className="card" data-t="consent">
        <h2>Patient education and consent</h2>
        {!p && <p className="muted">Select a patient in the worklist.</p>}
        {p && (
          <>
            <h3>{p.name} <span className="muted">{p.id}</span></h3>
            <div className="edu">
              <p><b>What a genetic test can and cannot tell you (invented teaching text).</b></p>
              <ul>
                <li>The test looks at specific genes chosen because of your family history.</li>
                <li>A result can be negative, positive, or uncertain. An uncertain result is not a diagnosis.</li>
                <li>Results can matter to relatives. You choose who is told.</li>
                <li>You can decline, and your care does not depend on this test.</li>
              </ul>
            </div>
            {p.consentedAt ? (
              <p className="ok">Consent already recorded. <button onClick={() => onOrder(p.id)}>Go to the order desk</button></p>
            ) : (
              <>
                <label className="row"><input id="consent-ack" type="checkbox" checked={seen} onChange={(e) => setSeen(e.target.checked)} /> The patient reviewed this education page.</label>
                <label className="row">Signed by <input id="consent-name" value={signer} onChange={(e) => setSigner(e.target.value)} placeholder="patient name" /></label>
                <button id="consent-go" disabled={!seen || !signer.trim()} onClick={record}>Record consent</button>
                <p className="muted">The Order button stays disabled until consent is recorded; the server enforces it too.</p>
              </>
            )}
            {msg && <p className="msg" data-t="consent-msg">{msg}</p>}
          </>
        )}
      </section>
    </div>
  );
}

function OrderDesk({ initialPatient }: { initialPatient: string | null }) {
  const [labs, setLabs] = useState<Lab[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [pid, setPid] = useState<string>(initialPatient ?? '');
  const [lab, setLab] = useState('QF');
  const [key, setKey] = useState(newKey());
  const [fail, setFail] = useState(0);
  const [msg, setMsg] = useState('');
  const [page, setPage] = useState(0);

  const load = useCallback(async () => {
    const d = await gql<{ labs: Lab[]; patients: Patient[]; orders: Order[]; session: { labFailNext: number } }>(
      `{ labs { code name panel turnaroundDays priceCents } patients(consentedOnly: true) { id name age sex consentedAt orderId reasons { code text } }
         orders { ${ORDER_FIELDS} } session { labFailNext } }`,
    );
    setLabs(d.labs); setPatients(d.patients); setOrders(d.orders); setFail(d.session.labFailNext);
    setPid((cur) => cur || d.patients[0]?.id || '');
  }, []);
  useEffect(() => { void load(); }, [load]);

  const place = `mutation($p: ID!, $l: String!, $k: String!) { placeOrder(patientId: $p, labCode: $l, idempotencyKey: $k) { replayed order { ${ORDER_FIELDS} } } }`;
  type Placed = { placeOrder: { replayed: boolean; order: Order } };
  const submit = async (twice: boolean) => {
    setMsg(twice ? 'Sending the same order twice with one key...' : 'Placing the order...');
    try {
      const calls = twice ? [gql<Placed>(place, { p: pid, l: lab, k: key }), gql<Placed>(place, { p: pid, l: lab, k: key })] : [gql<Placed>(place, { p: pid, l: lab, k: key })];
      const out = await Promise.all(calls);
      const ids = Array.from(new Set(out.map((o) => o.placeOrder.order.id)));
      const o = out[0].placeOrder.order;
      setMsg(
        twice
          ? `Sent ${out.length} requests with key ${key}: ${ids.length} order (${ids.join(', ')}), ${out.filter((x) => x.placeOrder.replayed).length} returned as a replay.`
          : `Order ${o.id} is ${o.status}${o.status === 'consented' ? `; ${o.lastError ?? 'waiting'}. Use Retry.` : ` as ${o.labRef}.`} Attempts: ${o.attempts}.`,
      );
      setKey(newKey());
      await load();
    } catch (e) {
      setMsg((e as Error).message);
    }
  };
  const arm = async (n: number) => {
    setMsg('Arming the lab fault...');
    try {
      const d = await gql<{ armLabFault: { labFailNext: number } }>('mutation($n: Int!) { armLabFault(count: $n) { labFailNext } }', { n });
      setFail(d.armLabFault.labFailNext);
      setMsg(armNote(n));
      await load();
    } catch (e) {
      setMsg((e as Error).message);
    }
  };
  const retry = async (id: string) => {
    setMsg(`Retrying ${id}...`);
    try {
      await gql('mutation($id: ID!) { retryOrder(orderId: $id) { id } }', { id });
      setMsg(`Retry sent for ${id}.`);
      await load();
    } catch (e) {
      setMsg((e as Error).message);
    }
  };
  const cur = patients.find((p) => p.id === pid);

  return (
    <div className="grid2">
      <section className="card" data-t="order-form">
        <h2>Smart order</h2>
        <label className="row">Patient
          <select id="o-patient" value={pid} onChange={(e) => setPid(e.target.value)}>
            {patients.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.id})</option>)}
          </select>
        </label>
        <div className="labs">
          {labs.map((l) => (
            <label key={l.code} className={lab === l.code ? 'lab pick' : 'lab'}>
              <input type="radio" name="lab" checked={lab === l.code} onChange={() => setLab(l.code)} />
              <b>{l.name}</b><br />{l.panel}<br /><span className="muted">{l.turnaroundDays} days, {money(l.priceCents)} (invented price)</span>
            </label>
          ))}
        </div>
        <label className="row">Idempotency key <input id="o-key" value={key} onChange={(e) => setKey(e.target.value)} /></label>
        <div className="btns">
          <button id="o-place" disabled={!cur} onClick={() => submit(false)}>Place order</button>
          <button id="o-double" disabled={!cur} onClick={() => submit(true)}>Double-submit (same key)</button>
        </div>
        <div className="btns">
          <button id="o-fail1" onClick={() => arm(1)}>Lab API fails once</button>
          <button id="o-fail3" onClick={() => arm(3)}>Lab API fails 3 times</button>
          <span className="muted">armed failures: {fail}</span>
        </div>
        {msg && <p className="msg" data-t="order-msg">{msg}</p>}
        <p className="note">Order state machine, idempotency key, outbox retry with backoff and dead-letter are tested code. No model is involved.</p>
      </section>
      <section className="card" data-t="orders">
        <h2>Orders <small>{orders.length}</small></h2>
        <div>
          {pageOf(orders, page, ORDERS_PAGE).map((o) => (
            <div key={o.id} className="order" data-order={o.id}>
              <div><b>{o.id}</b> {o.patientName} <span className="muted">{o.labCode} {o.labRef ?? ''}</span></div>
              <Steps status={o.status} />
              {o.lastError && <div className="warn">{o.lastError} (outbox: {o.outboxStatus})</div>}
              {o.status === 'consented' && o.outboxStatus === 'dead' && <button className="retry" onClick={() => retry(o.id)}>Retry</button>}
              <details><summary>{o.events.length} events, {o.attempts} attempts</summary>
                <ul className="log">{o.events.map((e, i) => <li key={i}>{clock(e.at)} {e.to}: {e.note}</li>)}</ul>
              </details>
            </div>
          ))}
        </div>
        <Pager page={page} total={orders.length} size={ORDERS_PAGE} onPage={setPage} />
      </section>
    </div>
  );
}

function Results() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [log, setLog] = useState<{ id: string; at: string; labCode: string; httpStatus: number; outcome: string }[]>([]);
  const [reports, setReports] = useState<{ id: string; patientName: string; orderId: string; report: string }[]>([]);
  const [rec, setRec] = useState<{ staleOrders: Order[]; orphanResults: LabResult[] }>({ staleOrders: [], orphanResults: [] });
  const [oid, setOid] = useState('');
  const [days, setDays] = useState(5);
  const [shown, setShown] = useState('');
  const [msg, setMsg] = useState('');
  const [page, setPage] = useState(0);

  const load = useCallback(async () => {
    const d = await gql<{ orders: Order[]; webhookLog: typeof log; ehrReports: typeof reports; reconciliation: typeof rec }>(
      `query($days: Int) { orders { ${ORDER_FIELDS} } webhookLog { id at labCode httpStatus outcome }
         ehrReports { id patientName orderId report }
         reconciliation(days: $days) { staleOrders { ${ORDER_FIELDS} } orphanResults { id externalId labCode orderId matched summary suggestedOrderId patientHint } } }`,
      { days },
    );
    setOrders(d.orders); setLog(d.webhookLog); setReports(d.ehrReports); setRec(d.reconciliation);
    const open = d.orders.filter((o) => o.status === 'accepted');
    setOid((cur) => (cur && open.some((o) => o.id === cur) ? cur : open[0]?.id ?? ''));
    return d.ehrReports;
  }, [days]);
  useEffect(() => { void load().then((r) => setShown((cur) => cur || r[0]?.id || '')); }, [load]);

  const sim = async (kind: string) => {
    setMsg('Sending the signed lab webhook...');
    const before = new Set(reports.map((r) => r.id));
    try {
      const d = await gql<{ simulateLabWebhook: { httpStatus: number; outcome: string } }>(
        'mutation($k: WebhookKind!, $o: ID) { simulateLabWebhook(kind: $k, orderId: $o) { httpStatus outcome } }', { k: kind, o: oid || null });
      setMsg(`HTTP ${d.simulateLabWebhook.httpStatus}: ${d.simulateLabWebhook.outcome}`);
    } catch (e) {
      setMsg((e as Error).message);
    }
    const now = await load();
    const fresh = now.find((r) => !before.has(r.id));
    if (fresh) { setShown(fresh.id); setPage(0); }
  };
  const fixOrphan = async (r: LabResult) => {
    setMsg(`Linking ${r.id} to ${r.suggestedOrderId}...`);
    try {
      await gql('mutation($r: ID!, $o: ID!) { repairOrphan(resultId: $r, orderId: $o) { id } }', { r: r.id, o: r.suggestedOrderId });
      setMsg(`Repaired: result ${r.id} linked to ${r.suggestedOrderId} and delivered to the EHR.`);
      const before = new Set(reports.map((x) => x.id));
      const now = await load();
      const fresh = now.find((x) => !before.has(x.id));
      if (fresh) { setShown(fresh.id); setPage(0); }
    } catch (e) {
      setMsg((e as Error).message);
    }
  };
  const fixStale = async (o: Order) => {
    setMsg(`Re-requesting the result for ${o.id}...`);
    try {
      await gql('mutation($o: ID!) { repairStale(orderId: $o) { id } }', { o: o.id });
      setMsg(`Repaired: result re-requested for ${o.id} and delivered to the EHR.`);
      const before = new Set(reports.map((x) => x.id));
      const now = await load();
      const fresh = now.find((x) => !before.has(x.id));
      if (fresh) { setShown(fresh.id); setPage(0); }
    } catch (e) {
      setMsg((e as Error).message);
    }
  };
  const report = reports.find((r) => r.id === shown);
  const open = orders.filter((o) => o.status === 'accepted');

  return (
    <div className="stack">
      <div className="grid2">
        <section className="card" data-t="inbox">
          <h2>Results inbox</h2>
          <label className="row">Order
            <select id="w-order" value={oid} onChange={(e) => setOid(e.target.value)}>
              {open.map((o) => <option key={o.id} value={o.id}>{o.id} {o.labRef} {o.patientName}</option>)}
            </select>
          </label>
          <div className="btns">
            <button id="w-result" onClick={() => sim('RESULT')}>Deliver result</button>
            <button id="w-dup" onClick={() => sim('DUPLICATE')}>Deliver twice (duplicate)</button>
            <button id="w-unknown" onClick={() => sim('UNKNOWN_ORDER')}>Result for unknown order</button>
            <button id="w-bad" onClick={() => sim('BAD_SIGNATURE')}>Bad signature</button>
          </div>
          {msg && <p className="msg" data-t="sim-msg">{msg}</p>}
          <p className="note">The lab signs each body with HMAC-SHA256. The desk recomputes it over the raw body: a mismatch is a 401, a repeat of the same lab result id is stored once, and a result with no order is parked for reconciliation. Open requests carry the header <code>x-demo-session: {sid}</code>.</p>
          <pre className="code">{sigLine('QF')}</pre>
          <table className="small">
            <thead><tr><th>Time</th><th>Lab</th><th>HTTP</th><th>Outcome</th></tr></thead>
            <tbody>{log.slice(0, 8).map((l) => <tr key={l.id}><td>{clock(l.at)}</td><td>{l.labCode}</td><td className={l.httpStatus >= 400 ? 'warn' : 'ok'}>{l.httpStatus}</td><td>{l.outcome}</td></tr>)}</tbody>
          </table>
        </section>
        <section className="card" data-t="ehr">
          <h2>Mock EHR <small>{reports.length} DiagnosticReports</small></h2>
          <p className="note">Each report is a FHIR R4 DiagnosticReport, checked against the HL7 R4 JSON schema before delivery. Synthetic content only.</p>
          <div>
            {pageOf(reports, page, EHR_PAGE).map((r) => (
              <div key={r.id} className={r.id === shown ? 'rep sel' : 'rep'} data-report={r.id} onClick={() => setShown(r.id)}>
                {r.patientName} <span className="muted">{r.orderId} {r.id}</span>
              </div>
            ))}
          </div>
          <Pager page={page} total={reports.length} size={EHR_PAGE} onPage={setPage} />
          {report && <pre className="code" data-t="fhir">{report.report}</pre>}
        </section>
      </div>
      <section className="card" data-t="reconcile">
        <h2>Reconciliation</h2>
        <label className="row">Orders with no result after <input id="r-days" type="number" min={1} max={30} value={days} onChange={(e) => setDays(Number(e.target.value) || 5)} /> days</label>
        <div className="grid2">
          <div>
            <h3>Orders with no result <small>{rec.staleOrders.length}</small></h3>
            <table className="small"><tbody>
              {rec.staleOrders.map((o) => (
                <tr key={o.id}><td>{o.id} {o.patientName}<br /><span className="muted">{o.labRef}, {o.ageDays} days</span></td>
                  <td><button className="repair-stale" onClick={() => fixStale(o)}>Repair: re-request</button></td></tr>
              ))}
              {rec.staleOrders.length === 0 && <tr><td className="ok">none</td></tr>}
            </tbody></table>
          </div>
          <div>
            <h3>Results with no order <small>{rec.orphanResults.length}</small></h3>
            <table className="small"><tbody>
              {rec.orphanResults.map((r) => (
                <tr key={r.id}><td><b>{r.id}</b> {r.labCode}<br /><span className="muted">{r.externalId}, patient {r.patientHint ?? '?'}</span></td>
                  <td><button className="repair-orphan" disabled={!r.suggestedOrderId} onClick={() => fixOrphan(r)}>{r.suggestedOrderId ? `Repair: link to ${r.suggestedOrderId}` : 'No candidate order'}</button></td></tr>
              ))}
              {rec.orphanResults.length === 0 && <tr><td className="ok">none</td></tr>}
            </tbody></table>
          </div>
        </div>
      </section>
    </div>
  );
}

const TRY = [
  'Triage: click a patient marked "needed" (consent). Tick the education box, type a name, Record consent. The Order button was disabled until then.',
  'Order: pick a lab, Place order, then Double-submit with the same key: two requests, one order.',
  'Press "Lab API fails once" and place an order: the desk retries with backoff and the order is accepted. "Fails 3 times" dead-letters it; use Retry.',
  'Results: Deliver result, then Deliver twice (one result stored), then Bad signature (HTTP 401).',
  'Reconciliation: Repair the result that has no order, and one order with no result. Check the mock EHR pane.',
];

export default function App() {
  const [tab, setTab] = useState<Tab>('triage');
  const [pid, setPid] = useState<string | null>(null);
  const [epoch, setEpoch] = useState(0);
  const reset = async () => {
    await gql('mutation { resetSession { sid } }');
    setPid(null);
    setEpoch((e) => e + 1);
  };
  return (
    <div className="app">
      <header>
        <div>
          <h1>Genetic test order and results desk</h1>
          <p className="muted">An order or a result is never lost or duplicated across EHR, lab and patient. All data is synthetic.</p>
        </div>
        <div className="badges">
          <span className="badge">Synthetic data</span>
          <span className="badge">Rules engine (no model)</span>
          <button id="reset-go" onClick={reset}>Reset demo data</button>
        </div>
      </header>
      <div className="banner">
        Patients, labs, prices and results are synthetic and invented. The criteria are illustrative, not clinical guidance. No HIPAA compliance is claimed.
        There is no AI model on this path: flags, the consent gate, the order state machine, signature checks, de-duplication and reconciliation are tested code that decides.
      </div>
      <details className="try" open data-t="try">
        <summary><b>Try this</b> (about 3 minutes)</summary>
        <ol>{TRY.map((t) => <li key={t}>{t}</li>)}</ol>
      </details>
      <nav>
        <button data-tab="triage" className={tab === 'triage' ? 'on' : ''} onClick={() => setTab('triage')}>1 Triage and consent</button>
        <button data-tab="order" className={tab === 'order' ? 'on' : ''} onClick={() => setTab('order')}>2 Smart order</button>
        <button data-tab="results" className={tab === 'results' ? 'on' : ''} onClick={() => setTab('results')}>3 Results and reconciliation</button>
      </nav>
      <main key={epoch}>
        {tab === 'triage' && <Triage onOrder={(id) => { setPid(id); setTab('order'); }} />}
        {tab === 'order' && <OrderDesk initialPatient={pid} />}
        {tab === 'results' && <Results />}
      </main>
      <footer>{FOOTER}</footer>
    </div>
  );
}
