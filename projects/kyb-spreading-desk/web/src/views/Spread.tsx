import { useState } from "react";
import { ok } from "../api";
import { useApp } from "../ctx";
import type { Detail, Finding, MappedLine } from "../types";
import { Btn, Card, Empty, money, pct1, x2 } from "../ui";

const ORDER: [string, string, boolean][] = [
  ["revenue", "Revenue", false], ["cogs", "Cost of goods sold", false], ["gross_profit", "Gross profit", true], ["payroll", "Payroll", false], ["rent", "Rent and occupancy", false],
  ["marketing", "Marketing", false], ["depreciation", "Depreciation", false], ["other_opex", "Other operating expense", false], ["total_opex", "Total operating expenses", true],
  ["operating_income", "Operating income", true], ["interest_expense", "Interest expense", false], ["other_income", "Other income", false], ["pretax_income", "Income before tax", true],
  ["income_tax", "Income tax", false], ["net_income", "Net income", true], ["cash", "Cash", false], ["receivables", "Receivables", false], ["inventory", "Inventory", false],
  ["other_current_assets", "Other current assets", false], ["total_current_assets", "Total current assets", true], ["fixed_assets", "Fixed assets, net", false], ["other_assets", "Other assets", false],
  ["total_assets", "Total assets", true], ["payables", "Payables", false], ["accrued", "Accrued expenses", false], ["current_ltd", "Current portion of debt", false],
  ["other_current_liab", "Other current liabilities", false], ["total_current_liab", "Total current liabilities", true], ["long_term_debt", "Long-term debt", false],
  ["shareholder_loans", "Owner loans", false], ["other_lt_liab", "Other long-term liabilities", false], ["total_liabilities", "Total liabilities", true], ["paid_in_capital", "Paid-in capital", false],
  ["retained_earnings", "Retained earnings", false], ["distributions", "Owner distributions", false], ["total_equity", "Total equity", true], ["total_liab_equity", "Total liabilities and equity", true],
];
const NAME = Object.fromEntries(ORDER.map(([id, n]) => [id, n]));

export default function SpreadView({ d }: { d: Detail }) {
  const { boot, go, setDetail, reload, mark, toast, busy, setBusy } = useApp();
  const sp = d.result.spread;
  const [sug, setSug] = useState<Record<number, { account: string; source: string; because: string }>>({});
  const [note, setNote] = useState("");
  if (!("years" in sp) || !d.spread_sql) return <Card title="Financial spreading"><Empty>Spreading is switched off in the {boot.tenants[d.result.tenant].name} workflow. Switch the workflow in the header, or edit it on the Workflow tab, and replay.</Empty></Card>;
  const cfg = boot.config[d.result.tenant];
  const years = sp.years.filter((y) => sp.ratios[y]?.revenue);
  const latest = sp.ratios[String(years[years.length - 1])];
  const table = d.spread_sql.table;
  const bad = new Set(sp.findings.map((f) => `${f.account}:${f.year}`));
  const review = sp.mapped.filter((m) => m.status === "review");

  const apply = async (f: Finding, s: Finding["suggestions"][number]) => {
    setBusy("fix");
    try { setDetail(await ok<Detail>("POST", `/cases/${d.summary.id}/fixes`, { line: s.line, year: s.year, value: s.to })); await reload(); mark("w2"); toast(`Line ${s.line} corrected to ${money(s.to)}; ${f.rule.replace("tie:", "")} now ties and the case re-ran.`); }
    catch (e) { toast(String(e)); }
    setBusy("");
  };
  const mapLine = async (no: number, account: string) => {
    setBusy("map");
    try { setDetail(await ok<Detail>("POST", `/cases/${d.summary.id}/lines/${no}/map`, { account })); await reload(); mark("w4"); toast("Mapping saved by you and the case re-ran."); }
    catch (e) { toast(String(e)); }
    setBusy("");
  };
  const ask = async (use_model: boolean) => {
    setBusy("suggest");
    try {
      const r = await ok<{ model_note: string; items: { line: number; suggestion: { account: string; source: string; because: string } | null }[] }>("POST", `/cases/${d.summary.id}/suggest`, { use_model });
      const next: typeof sug = {};
      r.items.forEach((i) => { if (i.suggestion) next[i.line] = i.suggestion; });
      setSug(next); setNote(r.model_note);
    } catch (e) { toast(String(e)); }
    setBusy("");
  };
  const rows = ORDER.filter(([id]) => table[id]);
  const limit = (v: number | null | undefined, lim: number, atLeast: boolean) => (v === null || v === undefined ? "bad" : (atLeast ? v >= lim : v <= lim) ? "good" : "bad");

  return (
    <>
      <div className="kpis">
        <div className={`kpi ${limit(latest?.dscr, cfg.min_dscr, true)}`}><small>Debt service coverage</small><b>{x2(latest?.dscr)}</b><span>policy: at least {cfg.min_dscr.toFixed(2)}x</span></div>
        <div className={`kpi ${limit(latest?.leverage, cfg.max_leverage, false)}`}><small>Liabilities to equity</small><b>{x2(latest?.leverage)}</b><span>policy: at most {cfg.max_leverage.toFixed(1)}x</span></div>
        <div className="kpi"><small>Current ratio</small><b>{x2(latest?.current_ratio)}</b><span>{years[years.length - 1]}</span></div>
        <div className="kpi"><small>Revenue growth</small><b>{pct1(latest?.growth)}</b><span>vs prior year</span></div>
        <div className="kpi"><small>Gross margin</small><b>{pct1(latest?.gross_margin)}</b><span>{years[years.length - 1]}</span></div>
      </div>

      {sp.findings.length > 0 && (
        <Card title="Totals that do not tie" aside={<span className="chip warn sm">{sp.findings.length}</span>} className="alert">
          {sp.findings.map((f, i) => (
            <div className="finding" key={i}>
              <div><b>{NAME[f.account] ?? f.account}</b>, {f.year}: printed {money(f.printed)}, parts add to {money(f.computed)}, off by {money(Math.abs(f.diff))}.</div>
              {f.suggestions.map((s) => (
                <div className="sug" key={s.line + s.kind}>
                  <span>{s.why} (line {s.line}, {s.label}).</span>
                  <Btn kind="primary sm" onClick={() => apply(f, s)} disabled={busy === "fix"} testid="apply-fix">Apply: {money(s.from)} to {money(s.to)}</Btn>
                </div>
              ))}
              {f.suggestions.length === 0 && <small className="hint">{f.hint}</small>}
            </div>
          ))}
        </Card>
      )}

      {review.length > 0 && (
        <Card title="Lines a person must place" aside={<span className="chip warn sm">{review.length}</span>} className="alert">
          <p className="hint">These lines are large enough, or debt-like enough, to move a ratio, and the rules will not guess. Rules and the model may suggest; a person decides.</p>
          <div className="row"><Btn onClick={() => ask(false)} disabled={busy === "suggest"}>Suggest with rules</Btn><Btn onClick={() => ask(true)} disabled={busy === "suggest"}>{busy === "suggest" ? "Asking..." : boot.model ? "Ask the model" : "Ask the model (none configured here)"}</Btn></div>
          {note && <p className="hint" data-testid="suggest-note">{note}</p>}
          <div className="scroll"><table className="tbl">
            <thead><tr><th>Line</th><th>Label as printed</th><th>Parked in</th><th>Suggestion</th><th>Place it</th></tr></thead>
            <tbody>{review.map((m) => <ReviewRow key={m.no} m={m} d={d} s={sug[m.no] ?? (m.hint ? { account: m.hint.account, source: "rules", because: m.hint.because } : undefined)} onSet={mapLine} />)}</tbody>
          </table></div>
        </Card>
      )}

      <Card title="Spread" aside={<small>click a number to see its source line</small>}>
        <div className="scroll"><table className="tbl spread">
          <thead><tr><th>Account</th>{years.map((y) => <th className="num" key={y}>{y}</th>)}</tr></thead>
          <tbody>{rows.map(([id, name, total]) => (
            <tr key={id} className={total ? "total" : ""}>
              <td>{name}</td>
              {years.map((y) => {
                const v = table[id]?.[String(y)];
                const line = sp.mapped.find((m) => m.account === id);
                return <td key={y} className={`num ${bad.has(`${id}:${y}`) ? "badcell" : ""}`}><button className="cell" onClick={() => line && go({ sub: "source", line: line.no })} title={line ? `line ${line.no}, page ${line.page}` : ""}>{money(v)}</button></td>;
              })}
            </tr>))}
          </tbody>
        </table></div>
        <details className="sql"><summary>The query behind this table: {d.spread_sql.rows} rows in {d.spread_sql.ms} ms</summary><pre className="code">{d.spread_sql.sql}</pre><small>Run against this visitor's own SQLite database; index on (case_id, run_id, account, year).</small></details>
      </Card>
    </>
  );
}

function ReviewRow({ m, d, s, onSet }: { m: MappedLine; d: Detail; s?: { account: string; source: string; because: string }; onSet: (no: number, a: string) => void }) {
  const allowed = d.accounts[m.section] ?? [];
  const [pick, setPick] = useState(s?.account ?? allowed[0]?.id ?? "");
  return (
    <tr>
      <td>{m.no}<small> p{m.page}</small></td>
      <td>{m.label}</td>
      <td>{NAME[m.account ?? ""] ?? "nothing"}<small className="blk">{m.note}</small></td>
      <td>{s ? <><b>{NAME[s.account]}</b><small className="blk">{s.source}: {s.because}</small></> : <small>no suggestion</small>}</td>
      <td>
        <select aria-label={`Account for line ${m.no}`} value={pick} onChange={(e) => setPick(e.target.value)}>{allowed.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select>
        <Btn kind="sm" onClick={() => onSet(m.no, pick)} testid={`place-${m.no}`}>Place</Btn>
      </td>
    </tr>
  );
}

export function SourceView({ d }: { d: Detail }) {
  const { nav, go } = useApp();
  const sp = d.result.spread;
  const mapped = new Map<number, MappedLine>(("mapped" in sp ? sp.mapped : []).map((m) => [m.no, m]));
  return (
    <Card title="Source document as uploaded" aside={<small>every spread number points at one of these lines</small>}>
      <div className="doc" role="region" aria-label="Source document">
        {d.doc.split("\n").map((ln, i) => {
          const m = /^\s*(\d+)\s{2}/.exec(ln);
          const no = m ? Number(m[1]) : null;
          const mp = no ? mapped.get(no) : undefined;
          const hl = no !== null && nav.line === no;
          return (
            <div key={i} className={`dl ${hl ? "hl" : ""} ${ln.startsWith("--") ? "pg" : ""}`} ref={hl ? (el) => el?.scrollIntoView({ block: "center" }) : undefined} onClick={() => no && go({ line: no })}>
              <pre>{ln || " "}</pre>
              {mp && <span className={`tagm m-${mp.status}`} title={mp.note}>{mp.account ? NAME[mp.account] : "unplaced"} · {mp.method}</span>}
            </div>
          );
        })}
      </div>
    </Card>
  );
}
