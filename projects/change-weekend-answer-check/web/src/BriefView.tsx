import { useEffect, useState } from "react";
import { post } from "./api";
import type { BriefTest, Fix, Scenario } from "./types";
import { withFact } from "./view";

const STATUS = {
  catches: "Catches it", sometimes: "Catches it sometimes", never: "Tests nothing", absent: "Not in this brief", unknown: "Not proven",
};

function Fact({ label, value, number, empty, onSave }: {
  label: string; value: string | number | null; number?: boolean; empty?: boolean; onSave: (v: string | number | null) => Promise<boolean>;
}) {
  const shown = value === null ? "" : String(value);
  const [text, setText] = useState(shown);
  useEffect(() => setText(shown), [shown]);
  const save = async () => {
    const t = text.trim();
    if (t === shown) return;
    const v = number ? (/^\d+$/.test(t) ? Number(t) : null) : t || null;
    if ((v === null && !empty) || !(await onSave(v))) setText(shown);
  };
  return <input aria-label={label} className={number ? "num" : "time"} value={text} inputMode={number ? "numeric" : undefined}
    onChange={(e) => setText(e.target.value)} onBlur={save} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />;
}

export function BriefView({ sc, rules, onBrief, fail }: {
  sc: Scenario; rules: Record<string, string>; onBrief: (sc: Scenario) => Promise<boolean>; fail: (m: string) => void;
}) {
  const [test, setTest] = useState<BriefTest | null>(null);
  const [yaml, setYaml] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setTest(null);
    post<BriefTest>("/api/test-brief", { scenario: sc }).then((t) => current && setTest(t), (e) => current && fail(e.message));
    return () => { current = false; };
  }, [sc]);

  const apply = (f: Fix) => onBrief(withFact(sc, f.path, f.to));
  const set = (path: (string | number)[]) => (v: string | number | null) => onBrief(withFact(sc, path, v));
  const dead = test?.traps.filter((t) => t.status === "never") ?? [];

  return (
    <>
      <section className="panel">
        <h2>{sc.title}</h2>
        <p className="brief">{sc.brief}</p>
        <h3>Which rules does this brief really test?</h3>
        <p className="small">For each rule, a planner follows all the others, does as much as possible, as early as possible, and forgets this one. If its plan still comes out right, the brief cannot tell a good answer from a lucky one.</p>
        {!test ? <p>Trying every order and owner.</p> : !test.solvable ? (
          <div className="broken">
            {test.conflict ? <>
              <h4>No plan can satisfy this brief</h4>
              <p>These cannot all hold for {test.conflict.changes.join(" and ")}:</p>
              <ul>{test.conflict.rules.map((r) => <li key={r}>{rules[r]}</li>)}</ul>
              <h4>{test.conflict.fixes.length ? "Smallest changes that give it an answer" : "No single number fixes it. Drop a change or split the work."}</h4>
              <div className="fixes">{test.conflict.fixes.map((f) => (
                <button key={f.label} onClick={() => apply(f)}>Set {f.label} to {f.to}<small>now {f.from}</small></button>
              ))}</div>
            </> : <p>The search ran out of time before it found a plan or proved there is none. Try fewer changes or people.</p>}
          </div>
        ) : <>
          <p><b>{test.deferred.some((d) => d.length)
            ? `There is a right answer, and it leaves out ${test.deferred.map((d) => d.join(" and ")).join(", or ")}.`
            : "There is a right answer that does all the work."}</b>
            {" "}{dead.length ? `${dead.length} rule${dead.length > 1 ? "s test" : " tests"} nothing yet.` : "Every rule in it can catch a mistake."}</p>
          <div className="scroll"><table className="traps">
            <thead><tr><th>Rule</th><th>Does the brief catch it?</th><th>What the forgetful plan gets wrong</th></tr></thead>
            <tbody>{test.traps.map((t) => (
              <tr key={t.rule} className={t.status}>
                <td>{t.title}</td>
                <td><b>{STATUS[t.status]}</b>{t.of > 0 && <small>{t.wrong} of {t.of} best plan{t.of > 1 ? "s" : ""} wrong</small>}</td>
                <td>{t.text}{t.fix && <button className="main" onClick={() => apply(t.fix!)}>Set {t.fix.label} to {t.fix.to}</button>}
                  {t.status === "never" && !t.fix && <small>No single number makes it matter.</small>}</td>
              </tr>
            ))}</tbody>
          </table></div>
        </>}
      </section>

      <section className="panel">
        <div className="head">
          <h3>Facts of the brief</h3>
          <button className="link" onClick={() => yaml !== null ? setYaml(null)
            : post<{ yaml: string }>("/api/brief/text", { scenario: sc }).then((r) => setYaml(r.yaml), (e) => fail(e.message))}>
            {yaml === null ? "Edit as YAML or paste your own" : "Back to the table"}</button>
        </div>
        {yaml !== null ? (
          <form onSubmit={async (e) => {
            e.preventDefault();
            try {
              const r = await post<{ scenario: Scenario }>("/api/brief/from-yaml", { yaml });
              if (await onBrief(r.scenario)) setYaml(null);
            } catch (err) { fail((err as Error).message); }
          }}>
            <textarea aria-label="Brief as YAML" className="code" rows={24} maxLength={20000} value={yaml} onChange={(e) => setYaml(e.target.value)} spellCheck={false} />
            <button className="main">Use this brief</button>
          </form>
        ) : <>
          <p className="small">Change a number and press Enter. Every answer is graded again.</p>
          <div className="scroll"><table className="facts">
            <thead><tr><th>Change</th><th>Work, min</th><th>Backout, min</th><th>Backup ready</th><th>Due</th><th>Who can do it</th><th>Approved by</th><th>Takes down</th><th>After</th></tr></thead>
            <tbody>{sc.changes.map((c, i) => (
              <tr key={c.id}>
                <td><b>{c.id}</b> {c.title}<small>{c.must ? "has to happen" : "may be left out"}</small></td>
                <td><Fact label={`${c.id} work minutes`} number value={c.minutes} onSave={set(["changes", i, "minutes"])} /></td>
                <td><Fact label={`${c.id} backout minutes`} number value={c.backout} onSave={set(["changes", i, "backout"])} /></td>
                <td><Fact label={`${c.id} backup ready`} empty value={c.backup_ready} onSave={set(["changes", i, "backup_ready"])} /></td>
                <td><Fact label={`${c.id} due`} empty value={c.due} onSave={set(["changes", i, "due"])} /></td>
                <td>{c.can_do.join(", ")}</td><td>{c.approved_by ?? ""}</td><td>{c.takes_down.join(", ")}</td><td>{c.after.join(", ")}</td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="scroll"><table className="facts">
            <thead><tr><th>Clock</th><th>From</th><th>To</th></tr></thead>
            <tbody>
              {sc.windows.map((w, i) => <tr key={i}><td>Change window</td>
                <td><Fact label="Window opens" value={w.opens} onSave={set(["windows", i, "opens"])} /></td>
                <td><Fact label="Window closes" value={w.closes} onSave={set(["windows", i, "closes"])} /></td></tr>)}
              {sc.freezes.map((f, i) => <tr key={`f${i}`}><td>{f.system} frozen<small>{f.reason}</small></td>
                <td><Fact label={`${f.system} freeze starts`} value={f.starts} onSave={set(["freezes", i, "starts"])} /></td>
                <td><Fact label={`${f.system} freeze ends`} value={f.ends} onSave={set(["freezes", i, "ends"])} /></td></tr>)}
              {sc.people.map((p, i) => <tr key={p.name}><td>{p.name} on shift</td>
                <td><Fact label={`${p.name} on shift from`} value={p.on} onSave={set(["people", i, "on"])} /></td>
                <td><Fact label={`${p.name} on shift to`} value={p.off} onSave={set(["people", i, "off"])} /></td></tr>)}
            </tbody>
          </table></div>
        </>}
      </section>
    </>
  );
}
