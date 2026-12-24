import { useState } from "react";
import type { Component, Facts } from "./core/package";
import { countQuery } from "./core/plan";
import { fits, type Decision, type Finding, type Input, type Result } from "./core/rehearse";
import { changeText, factName, headline, permissions, place, type Names } from "./core/words";

type Props = {
  finding: Finding; input: Input; result: Result; names: Names;
  onDecide: (d: Decision | null) => void; onCount: (key: string, n: number | null) => void; onSetting: (name: string, value: string) => void;
};

function why(f: Finding, input: Input): string {
  const v = input.installed?.version ?? "the installed version", kind = f.component.kind;
  switch (f.kind) {
    case "hidden":
      if (f.lost.length) return "Its unmanaged layer goes away, so the release shows, and what production had changed is gone.";
      if (!f.hidden.length) return "Its unmanaged layer goes away, and nothing in it is missing from the release.";
      if (f.silent) return `Production's copy is the same as ${v}, but it was saved in production, so it has an unmanaged layer. That layer stays on top and the old version keeps running.`;
      return kind === "form"
        ? `Forms merge section by section. Someone changed this section in production, so production's section stays on top.${input.overwrite ? " Overwrite customizations does not apply to forms." : ""}`
        : `A ${kind} is not merged. Production's unmanaged layer is on top, so the whole ${kind} stays as it is.`;
    case "kept": return "Production has its own change here. The release changes nothing it would hide, so it stays.";
    case "privileges": return "Importing a custom security role replaces its privileges. What production added is removed, and what production took away comes back, whichever solution action you choose.";
    case "clash": return "Test and production each took the next free number for a new option. Rows only store the number, so one of the two meanings will be wrong. No import setting repairs that.";
    case "options": return "The option is no longer defined after the import. Rows that store the number keep it, without a label.";
    case "delete": return kind === "column" || kind === "table"
      ? `It is in ${v} and not in the release. ${input.action === "stage" ? "Stage for upgrade keeps it until you apply the upgrade, so the values can be copied first." : "An upgrade deletes it, and its values with it."}`
      : `It is in ${v} and not in the release, so the upgrade deletes it.`;
    case "leftover": return "Update never deletes. The release no longer has this component, so Test and production drift apart from here.";
    case "above": return `${f.above} was installed later and holds the same component. Its layer is above yours, and overwrite does not change that.`;
    case "setting": return f.value ? (f.status === "open" ? "The variable is of type Number. The deployment settings give it text." : "The value goes in with the deployment settings file.") : kind === "variable"
      ? "The definition has no default and the deployment settings give it no value, so whatever reads it finds it empty."
      : "The deployment settings name no connection, so flows that use it stay off.";
  }
}

function FormView({ facts, other, names }: { facts?: Facts; other?: Facts; names: Names }) {
  const sections = new Map<string, { label: string; fields: [string, string][] }>();
  for (const [k, v] of Object.entries(facts ?? {})) {
    const [s, type, field] = k.split("|");
    const at = sections.get(s) ?? { label: s, fields: [] };
    if (type === "section") at.label = v; else at.fields.push([field, v]);
    sections.set(s, at);
  }
  return <div className="form">{[...sections].map(([id, s]) => <fieldset key={id}><legend>{s.label}</legend>
    {s.fields.map(([f, label]) => <div key={f} className={other && other[`${id}|field|${f}`] === undefined ? "field only" : "field"} title={names(f)}><span>{label}</span><i>---</i></div>)}
  </fieldset>)}</div>;
}

function ViewView({ facts, other, names }: { facts?: Facts; other?: Facts; names: Names }) {
  const list = (g: string) => Object.keys(facts ?? {}).filter((k) => k.startsWith(`${g}|`));
  const mark = (k: string) => (other && other[k] === undefined ? "only" : "");
  return <div className="view">
    <div className="scroll"><table><thead><tr>{list("column").map((k) => <th key={k} className={mark(k)}>{names(k.slice(7))}</th>)}</tr></thead>
      <tbody><tr>{list("column").map((k) => <td key={k}>...</td>)}</tr></tbody></table></div>
    <ul>{[...list("filter"), ...list("sort")].map((k) => <li key={k} className={mark(k)}>{factName(k, names)}</li>)}</ul>
  </div>;
}

/** The steps of a flow in file order, with the ones inside a condition indented. */
function steps(facts?: Facts): { id: string; name: string; depth: number }[] {
  const seen = new Map<string, { id: string; name: string; depth: number }>();
  for (const k of Object.keys(facts ?? {})) {
    const p = k.slice(5).split("/");
    p.forEach((part, i) => {
      if ((part !== "actions" && part !== "triggers") || !p[i + 1]) return;
      const id = p.slice(0, i + 2).join("/");
      if (!seen.has(id)) seen.set(id, { id, name: p[i + 1].replace(/_/g, " "), depth: p.slice(0, i).filter((x) => x === "actions").length });
    });
  }
  return [...seen.values()];
}
const FlowView = ({ facts, other }: { facts?: Facts; other?: Facts }) => {
  const there = new Set(steps(other).map((s) => s.id));
  return <ol className="flow">{steps(facts).map((s) => <li key={s.id} style={{ marginLeft: s.depth * 18 }} className={other && !there.has(s.id) ? "only" : ""}>{s.name}</li>)}</ol>;
};

function Compare({ c, input, result, names }: { c: Component; input: Input; result: Result; names: Names }) {
  const tested = input.release.components.get(c.key)?.facts, after = result.after.get(c.key);
  const Side = { form: FormView, view: ViewView, flow: FlowView }[c.kind as string];
  if (Side) return <div className="sides">
    <section><h4>What you tested</h4><Side facts={tested} other={after} names={names} /></section>
    <section><h4>Production after this import</h4><Side facts={after} other={tested} names={names} /></section>
    <p className="legend"><span className="only">Marked</span> is only on that side.</p>
  </div>;
  const now = input.snapshot?.components.get(c.key)?.facts ?? input.installed?.components.get(c.key)?.facts ?? {};
  const keys = [...new Set([...Object.keys(now), ...Object.keys(tested ?? {}), ...Object.keys(after ?? {})])];
  const cell = (v?: string) => v ?? "none";
  return <div className="scroll"><table className="facts"><thead><tr><th>{c.kind === "role" ? "Privilege" : c.kind === "choice" ? "Stored value" : "Property"}</th><th>Production now</th><th>Tested</th><th>After this import</th></tr></thead>
    <tbody>{keys.map((k) => <tr key={k} className={now[k] !== after?.[k] || tested?.[k] !== after?.[k] ? "diff" : ""}>
      <td><code>{k.split("|").slice(1).join("|") || factName(k, names)}</code></td><td>{cell(now[k])}</td><td>{cell(tested?.[k])}</td><td><b>{cell(after?.[k])}</b></td></tr>)}</tbody></table></div>;
}

function Layers({ f, input }: { f: Finding; input: Input }) {
  const { release, installed, snapshot, others, decisions, action } = input, key = f.key;
  const active = !!snapshot?.components.has(key) && decisions[key] !== "nolayer";
  const cleared = decisions[key] === "release" || (input.overwrite && f.component.kind !== "form");
  const above = others.filter((o) => o.components.has(key));
  const merge = f.component.kind === "form" ? "changed sections win" : f.component.kind === "role" ? "replaced by the import" : f.component.kind === "choice" ? "own options win" : "wins";
  return <div className="layers"><h4>Solution layers after the import</h4><ol>
    {active && <li className={cleared || f.component.kind === "role" ? "off" : "win"}><b>Unmanaged layer</b><span>{f.component.kind === "role" ? merge : cleared ? (decisions[key] === "release" ? "removed in the release plan" : "overwritten") : merge}</span></li>}
    {above.map((o) => <li key={o.uniqueName} className={active && !cleared ? "" : "win"}><b>{o.label} {o.version}</b><span>{active && !cleared ? "" : "wins"}</span></li>)}
    {release.components.has(key) && <li className={(!active || cleared || f.component.kind === "role") && !above.length ? "win" : ""}><b>{release.label} {release.version}</b><span>this release</span></li>}
    {installed?.components.has(key) && <li className="old"><b>{installed.label} {installed.version}</b><span>{action === "stage" ? "until the upgrade is applied" : action === "update" && !release.components.has(key) ? "stays" : "replaced"}</span></li>}
  </ol></div>;
}

const LABEL: Record<Decision, (f: Finding) => [string, string]> = {
  carry: (f) => ["Keep production's change", f.kind === "clash" ? "Give the release's option a new number in Dev, then rebuild" : "Add it in Dev, then rebuild the package"],
  release: (f) => ["Let the release win", f.kind === "privileges" ? (permissions(f).back ? "Give up production's changes to the role" : "Accept that the privilege goes") : f.ifReleaseWins.length ? "Remove the layer and give up production's change" : "Remove the layer. Nothing is lost"],
  nolayer: () => ["There is no unmanaged layer", "It is in the snapshot by mistake"],
  accept: (f) => ["Leave it", `${f.above} is meant to win`],
};

export function Detail(p: Props) {
  const { finding: f, input, result, names } = p, c = f.component;
  const [value, setValue] = useState(f.value ?? ""), [query, setQuery] = useState(false);
  const chosen = input.decisions[f.key];
  const compare = c.kind !== "variable" && c.kind !== "connection" && f.kind !== "delete" && f.kind !== "leftover";
  return <article className="detail" id="detail">
    <p className="kind">{place(c, names)}</p>
    <h3>{c.name}</h3>
    <p className={`head ${f.status}`}>{headline(f)}</p>
    <p>{why(f, input)}</p>
    {f.countKeys && <div className="count">{f.countKeys.map((key) => <label key={key}>Rows in production {key.includes("=") ? <>with <code>{key}</code></> : key.includes(".") ? <>with a value in <code>{key}</code></> : <>of <code>{key}</code></>}
        <input type="number" min={0} max={999999999} inputMode="numeric" placeholder="not counted" value={input.counts[key] ?? ""} onChange={(e) => p.onCount(key, e.target.value === "" ? null : Math.min(999999999, Math.max(0, Math.floor(Number(e.target.value)))))} /></label>)}
      <button className="link" onClick={() => setQuery(!query)}>{query ? "Hide the query" : "Show the query that counts them"}</button>
      {query && f.countKeys.map((key) => <pre key={key}>{countQuery(key)}</pre>)}
    </div>}
    {f.kind === "setting" && <form className="count" onSubmit={(e) => { e.preventDefault(); if (value.trim() && fits(c, value)) p.onSetting(c.text, value.trim()); }}>
      <label>{c.kind === "variable" ? "Value" : "Connection ID"} for production, <code>{c.text}</code><input value={value} maxLength={500} placeholder={c.text === "mg_SecondApprovalLimit" ? "25000" : ""} onChange={(e) => setValue(e.target.value)} /></label>
      {!!value.trim() && !fits(c, value) && <p className="warn">This variable is a number. Type digits only, for example 25000.</p>}
      <button disabled={!value.trim() || !fits(c, value)}>Save to deployment settings</button>
    </form>}
    {compare && <Compare c={c} input={input} result={result} names={names} />}
    {f.ifReleaseWins.length > 0 && f.kind !== "clash" && f.kind !== "privileges" && <div className="own"><h4>Only in production</h4><ul>{f.ifReleaseWins.slice(0, 8).map((x) => <li key={x.fact}>{changeText(x, names)}</li>)}{f.ifReleaseWins.length > 8 && <li>and {f.ifReleaseWins.length - 8} more</li>}</ul></div>}
    {compare && <Layers f={f} input={input} />}
    {f.options.length > 0 && <div className="decide"><h4>Your decision</h4>{f.options.map((d) => {
      const [name, note] = LABEL[d](f);
      return <button key={d} aria-pressed={chosen === d} onClick={() => p.onDecide(chosen === d ? null : d)}><b>{name}</b><span>{note}</span></button>;
    })}
      {(f.kind === "clash" || f.kind === "options") && chosen === "release" && f.status === "open" && <p className="warn">Rows in production still use the number, or have not been counted, so this stays open. Set the count to 0 once they are converted.</p>}
    </div>}
    {f.kind === "delete" && f.status === "open" && <p className="warn">Choose <b>Stage for upgrade</b> above to copy the values before the column goes.</p>}
  </article>;
}
