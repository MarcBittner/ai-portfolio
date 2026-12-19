import { useState } from "react";
import { ok } from "../api";
import { useApp } from "../ctx";
import type { Config, Outcome, Summary } from "../types";
import { Btn, Card, OutcomeChip } from "../ui";

interface Change { id: string; name: string; before: Outcome | null; before_tenant: string | null; after: Outcome; changed: boolean; reasons: string[] }

const LIMITS: { key: keyof Config; label: string; step: number; unit: string; help: string }[] = [
  { key: "min_years", label: "Minimum years in business", step: 0.5, unit: "years", help: "Below this the case is referred." },
  { key: "min_dscr", label: "Minimum debt service coverage", step: 0.05, unit: "x", help: "Net income plus depreciation plus interest, over interest plus current debt." },
  { key: "max_leverage", label: "Maximum liabilities to equity", step: 0.1, unit: "x", help: "Negative equity always fails." },
  { key: "screen_threshold", label: "Screening similarity threshold", step: 0.01, unit: "", help: "An owner name at or above this similarity to a list entry holds the case." },
  { key: "ubo_pct", label: "Beneficial owner threshold", step: 5, unit: "%", help: "Owners at or above this share are screened and must be people." },
];

export default function Workflow() {
  const { boot, setBoot, setCases, reload, mark, toast, busy, setBusy } = useApp();
  const [changes, setChanges] = useState<Change[] | null>(null);
  const [ms, setMs] = useState(0);
  const tenant = boot.tenant;
  const cfg = boot.config[tenant];

  const save = async (patch: Partial<Config>) => {
    const r = await ok<{ tenant: string; config: Record<string, Config> }>("PUT", "/workflow", { config: patch });
    setBoot({ ...boot, config: r.config });
  };
  const pick = async (t: string) => { await ok("PUT", "/workflow", { tenant: t }); setBoot({ ...boot, tenant: t }); setChanges(null); };
  const replay = async () => {
    setBusy("replay");
    try {
      const r = await ok<{ changes: Change[]; ms: number; cases: Summary[] }>("POST", "/workflow/replay");
      setChanges(r.changes); setMs(r.ms); setCases(r.cases); await reload(); mark("w5");
      toast(`Replayed ${r.changes.length} cases in ${r.ms} ms; ${r.changes.filter((c) => c.changed).length} decisions changed.`);
    } catch (e) { toast(String(e)); }
    setBusy("");
  };

  return (
    <>
      <div className="two">
        {Object.entries(boot.tenants).map(([k, t]) => (
          <button key={k} className={`tenant-card ${tenant === k ? "on" : ""}`} onClick={() => pick(k)} data-testid={`tenant-${k}`}>
            <b>{t.name}</b><span>{t.blurb}</span>{tenant === k && <em>editing this workflow</em>}
          </button>
        ))}
      </div>
      <div className="two">
        <Card title="Steps" aside={<small>{boot.tenants[tenant].name}</small>}>
          {Object.entries(boot.steps).map(([id, name]) => (
            <label className="toggle" key={id}>
              <input type="checkbox" checked={cfg.steps[id]} onChange={(e) => save({ steps: { ...cfg.steps, [id]: e.target.checked } })} data-testid={`step-${id}`} />
              <span><b>{name}</b>
                <small>{{ entity: "State registry lookup: active, name, address, age.", ownership: "Shares add to 100 and every large owner is a person.", screening: "Owners against sanctions, PEP and adverse-media lists.", spreading: "Read three years of statements into a spread and tie the totals.", policy: "Years in business, coverage and leverage limits." }[id]}</small></span>
            </label>
          ))}
        </Card>
        <Card title="Limits">
          {LIMITS.map((l) => (
            <label className="field" key={l.key}>
              <span>{l.label}<small>{l.help}</small></span>
              <span className="num-in"><input type="number" step={l.step} value={cfg[l.key] as number} onChange={(e) => e.target.value !== "" && save({ [l.key]: Number(e.target.value) } as Partial<Config>)} aria-label={l.label} data-testid={`limit-${l.key}`} /> {l.unit}</span>
            </label>
          ))}
        </Card>
      </div>
      <Card title="Replay every case under this workflow" aside={<Btn kind="primary" onClick={replay} disabled={busy === "replay"} testid="replay">{busy === "replay" ? "Replaying..." : "Replay all cases"}</Btn>}>
        <p className="hint">A workflow change is a release. Replay runs all cases again and lists what moves, before anything depends on it. Analyst work (dispositions, mappings, corrections) is kept and applied again.</p>
        {changes && (
          <>
            <table className="tbl"><thead><tr><th>Case</th><th>Before</th><th>After</th><th>Why now</th></tr></thead>
              <tbody>{changes.map((c) => (
                <tr key={c.id} className={c.changed ? "moved" : ""}>
                  <td>{c.name}</td><td><OutcomeChip o={c.before} small /></td><td><OutcomeChip o={c.after} small /> {c.changed && <b className="arrow">changed</b>}</td>
                  <td>{c.reasons.length ? c.reasons.join("; ") : "every check passed"}</td>
                </tr>))}</tbody></table>
            <small className="hint">{changes.filter((c) => c.changed).length} of {changes.length} decisions changed · replay took {ms} ms</small>
          </>
        )}
      </Card>
    </>
  );
}
