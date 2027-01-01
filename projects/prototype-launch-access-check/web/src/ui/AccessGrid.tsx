import { useState } from "react";
import { ACTION_WORD, scopeWord } from "../engine/decide";
import { describeLink, flagColumns, granted, ownerLinks, staffMarks } from "../engine/inspect";
import type { RunResult } from "../engine/run";
import { ROLES, type Agreement, type Cell, type Role, type Rule, type Scope, type StaffMark } from "../engine/types";

const HEAD: Record<Role, [string, string]> = {
  visitor: ["Visitor", "not signed in"], educator: ["Educator", "signed in"], staff: ["Staff", "your own team"],
};
const STATUS = { kept: "", leak: "leak", lockout: "locked out", both: "leak and locked out", unproven: "not tried" } as const;

interface Props { result: RunResult; agreement: Agreement; onChange: (a: Agreement) => void; busy: boolean; decision: string; onDecision: () => void }

export function AccessGrid({ result, agreement, onChange, busy, decision, onDecision }: Props) {
  const [picked, setPicked] = useState<{ table: string; role: Role; action: Cell["action"] } | null>(null);
  const { schema, report } = result;
  const tables = Object.keys(result.agreement.rules).filter((t) => agreement.rules[t]);
  const setRule = (t: string, r: Partial<Rule>) => onChange({ ...agreement, rules: { ...agreement.rules, [t]: { ...agreement.rules[t], ...r } } });
  const marks = staffMarks(schema);
  const sameMark = (m: StaffMark) => m.kind === agreement.staff.kind && (m.kind === "claim" || (agreement.staff.kind === "column" && m.table === agreement.staff.table && m.column === agreement.staff.column));

  return <>
    <p>Each line is a promise, with the answer the database gave. Press one to change it. An educator also has what a visitor has, and staff also have what an educator has.</p>
    <div className="staff">
      <label>Staff are the people with{" "}
        <select disabled={busy} value={marks.findIndex(sameMark)} onChange={(e) => onChange({ ...agreement, staff: marks[Number(e.target.value)] })}>
          {marks.findIndex(sameMark) < 0 && <option value={-1}>choose</option>}
          {marks.map((m, i) => <option key={i} value={i}>{m.kind === "column" ? `${m.table}.${m.column}` : `app_metadata ${m.key}`} = {m.value}</option>)}
        </select>
      </label>
    </div>
    <div className="grid">
      <div className="row top" aria-hidden="true"><div>Table</div>{ROLES.map((r) => <div key={r}><b>{HEAD[r][0]}</b> {HEAD[r][1]}</div>)}</div>
      {tables.map((t) => {
        const rule = agreement.rules[t];
        const rel = schema.relations.find((r) => r.name === t)!;
        const extras = report.extras.filter((e) => e.table === t);
        const sel = picked?.table === t ? picked : null;
        const cell = sel && report.cells.find((c) => c.table === t && c.role === sel.role && c.action === sel.action);
        return (
          <div key={t} className="row">
            <div className="name">
              <b>{t}</b>{rel.kind !== "table" && <span className="tag">view</span>}{rule.personal && <span className="tag person">personal data</span>}
              <span className="fine">{rule.link ? `belongs to: ${describeLink(rule.link)}` : "belongs to nobody"}</span>
            </div>
            {ROLES.map((role) => (
              <div key={role} className="cell">
                <span className="who">{HEAD[role][0]}</span>
                {report.cells.filter((c) => c.table === t && c.role === role).map((c) => {
                  const on = sel?.role === role && sel.action === c.action;
                  return (
                    <button key={c.action} className={`promise ${c.status} ${c.scope === "none" ? "none" : ""}`} aria-pressed={on}
                      onClick={() => setPicked(on ? null : { table: t, role, action: c.action })}>
                      <span>{ACTION_WORD[c.action]}: {words(rule, c)}</span>
                      {STATUS[c.status] ? <b>{STATUS[c.status]}</b> : <i aria-label="kept">✓</i>}
                    </button>
                  );
                })}
              </div>
            ))}
            {extras.length > 0 && (
              <div className="extras">
                {extras.map((e) => <span key={e.kind + e.label + e.role} className={`promise ${e.status}`}>
                  <span>{HEAD[e.role][0]} must not {e.label}</span>{STATUS[e.status] ? <b>{STATUS[e.status]}</b> : <i aria-label="kept">✓</i>}
                </span>)}
              </div>
            )}
            {sel && cell && (
              <div className="edit">
                <label>{HEAD[sel.role][0]} may {ACTION_WORD[sel.action]} in {t}:{" "}
                  <select disabled={busy} value={rule.scopes[sel.role][sel.action]} onChange={(e) => setRule(t, {
                    scopes: { ...rule.scopes, [sel.role]: { ...rule.scopes[sel.role], [sel.action]: e.target.value as Scope } },
                  })}>
                    <option value="none">nothing</option>
                    {rule.link && <option value="own">own rows</option>}
                    {rule.flag && <option value="flagged">only rows marked {rule.flag}</option>}
                    <option value="all">every row</option>
                  </select>
                </label>
                <p className="fine">{outcome(cell)}</p>
                <div className="now" role="status">{busy ? "Trying it..." : <><span>Decision now: <b>{decision}</b></span><button onClick={onDecision}>Go to the decision</button></>}</div>
                <label>A row belongs to a person through:{" "}
                  <select disabled={busy} value={JSON.stringify(rule.link)} onChange={(e) => {
                    const link = JSON.parse(e.target.value) as Rule["link"];
                    setRule(t, { link, scopes: link ? rule.scopes : without(rule.scopes, "own") });
                  }}>
                    <option value="null">nobody</option>
                    {ownerLinks(schema, t).map((l) => <option key={JSON.stringify(l)} value={JSON.stringify(l)}>{describeLink(l)}</option>)}
                  </select>
                </label>
                {flagColumns(rel).length > 0 && (
                  <label>Yes/no column that opens a row:{" "}
                    <select disabled={busy} value={rule.flag ?? ""} onChange={(e) => setRule(t, { flag: e.target.value || null, scopes: e.target.value ? rule.scopes : without(rule.scopes, "flagged") })}>
                      <option value="">none</option>
                      {flagColumns(rel).map((c) => <option key={c}>{c}</option>)}
                    </select>
                  </label>
                )}
                <label className="tick"><input type="checkbox" disabled={busy} checked={rule.personal} onChange={(e) => setRule(t, { personal: e.target.checked })} /><span>Holds personal data</span></label>
                {rel.kind === "table" && (
                  <fieldset className="locked"><legend>Columns only staff may set</legend>
                    {rel.columns.filter((c) => !c.pk && !c.generated).map((c) => {
                      const mark = agreement.staff.kind === "column" && agreement.staff.table === t && agreement.staff.column === c.name;
                      return <label className="tick" key={c.name}><input type="checkbox" disabled={busy || mark} checked={rule.locked.includes(c.name)}
                        onChange={(e) => setRule(t, { locked: e.target.checked ? [...rule.locked, c.name] : rule.locked.filter((x) => x !== c.name) })} /><span>{c.name}{mark ? " (marks staff)" : ""}</span></label>;
                    })}
                  </fieldset>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  </>;
}

const words = (rule: Rule, c: Cell) => {
  const before = ROLES[ROLES.indexOf(c.role) - 1];
  if (c.scope !== "none" || !before || !granted(rule, before, c.action).length) return scopeWord(rule, c.scope);
  return before === "educator" && rule.scopes.educator[c.action] !== "none" ? "as an educator" : "as a visitor";
};

const without = (scopes: Rule["scopes"], gone: Scope) => Object.fromEntries(
  Object.entries(scopes).map(([r, a]) => [r, Object.fromEntries(Object.entries(a).map(([k, v]) => [k, v === gone ? "none" : v]))]),
) as Rule["scopes"];

function outcome(c: Cell): string {
  if (c.status === "unproven") return `Not tried. ${c.reason}`;
  if (c.status === "leak") return `Leak: ${c.leaked} of the tries on rows that are not for them got through.`;
  if (c.status === "lockout") return `Locked out: ${c.blocked} of the tries on rows meant for them were refused.`;
  if (c.status === "both") return `${c.leaked} tries that should fail got through, and ${c.blocked} that should work were refused.`;
  return "Kept: what should work worked, and what should fail failed.";
}
