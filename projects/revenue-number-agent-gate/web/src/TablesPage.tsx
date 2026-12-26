import { useEffect, useState } from "react";
import { getSql, TABLES, type Texts } from "./api.ts";

const TITLES: Record<string, string> = {
  crm: "CRM accounts", billing: "Billing subscriptions", ledger: "Ledger bookings", rates: "Exchange rates", notices: "Notices sent", loads: "Last loads",
  contracts: "Contracts",
};
const HELP: Record<string, string> = {
  contracts: "Owners, deadlines, which system decides each field, what an agent may write, and what each agent needs. YAML.",
  crm: "billing_id links an account to billing. Leave it empty when there is no link.",
  billing: "The record for seats, price, period, currency and dates.",
  ledger: "What was booked for each firm, in US dollars. Only the last month in the table is compared.",
  rates: "US dollars for one unit of the currency: the agreed rate, and the one of the month before.",
  notices: "Which owner was told about which firm and cause, and when.",
  loads: "When each system was last loaded.",
};

export function TablesPage({ draft, setDraft, check }: { draft: Texts; setDraft: (t: Texts) => void; check: (t: Partial<Texts>) => Promise<void> }) {
  const [at, setAt] = useState<string>("contracts");
  const [sql, setSql] = useState<Record<string, string> | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { getSql().then(setSql).catch(() => setSql({})); }, []);
  const run = async () => {
    setBusy(true); setError("");
    const { crm, billing, ledger, rates, notices, loads, contracts, now } = draft;
    try { await check({ crm, billing, ledger, rates, notices, loads, contracts, now }); } catch (e) { setError((e as Error).message); setBusy(false); }
  };
  const open = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > 300_000) return setError(`${file.name} is larger than 300 KB.`);
    const text = await file.text();
    setError(""); setDraft({ ...draft, [at]: text });
  };
  const pick = (t: string) => {
    setAt(t);
    if (innerWidth <= 900) requestAnimationFrame(() => document.getElementById("pad")?.scrollIntoView({ block: "start" }));
  };
  const isSql = at.startsWith("sql:");
  return (
    <div className="tables">
      <section className="lead">
        <h1>The tables and the contracts behind the decision</h1>
        <p className="answer">Edit them or paste your own exports. They are sent to the server for each answer and are not kept there.
          Changes that an agent wrote are dropped when you check new tables.</p>
        <p className="acts"><button className="go" onClick={run} disabled={busy}>{busy ? "Checking…" : "Check my tables"}</button>
          <label className="today">Today is <input value={draft.now} maxLength={16} onChange={(e) => setDraft({ ...draft, now: e.target.value })} /></label></p>
        {error && <p className="bad" role="alert">{error}</p>}
      </section>
      <div className="editor">
        <aside>
          {["contracts", ...TABLES].map((t) => <button key={t} className={at === t ? "file on" : "file"} onClick={() => pick(t)}>{TITLES[t]}</button>)}
          <h2>The SQL that runs</h2>
          {Object.keys(sql ?? {}).map((t) => <button key={t} className={at === `sql:${t}` ? "file on" : "file"} onClick={() => pick(`sql:${t}`)}>{t}.sql</button>)}
        </aside>
        {isSql ? <div id="pad"><p className="small">Read only. Names that begin with $ are filled in as values.</p><pre>{sql?.[at.slice(4)]}</pre></div>
          : <div id="pad"><label className="pad"><span><b>{TITLES[at]}.</b> {HELP[at]}</span>
              <textarea spellCheck={false} value={draft[at as keyof Texts]} onChange={(e) => setDraft({ ...draft, [at]: e.target.value })} /></label>
              <label className="up">Open a file instead <input type="file" accept={at === "contracts" ? ".yaml,.yml" : ".csv"} onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} /></label></div>}
      </div>
    </div>
  );
}
