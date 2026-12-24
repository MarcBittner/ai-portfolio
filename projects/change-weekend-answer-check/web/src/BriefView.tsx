import { useEffect, useState } from "react";
import { post } from "./api";
import type { BriefTest, Fix, Scenario } from "./types";
import { withFact } from "./view";

const STATUS = {
  catches: "Catches it", sometimes: "Catches it sometimes", never: "Tests nothing", absent: "Not in this brief", unknown: "Not proven",
};

function Fact({ label, value, number, empty, onSave, fail }: {
  label: string; value: string | number | null; number?: boolean; empty?: boolean; onSave: (v: string | number | null) => Promise<boolean>; fail: (m: string) => void;
}) {
  const shown = value === null ? "" : String(value);
  const [text, setText] = useState(shown);
  useEffect(() => setText(shown), [shown]);
  const save = async () => {
    const t = text.trim();
    if (t === shown) return;
    const v = number ? (/^\d+$/.test(t) ? Number(t) : null) : t || null;
    if (v === null && !empty) fail(`${label} needs ${number ? "a whole number of minutes" : "a day and time such as Sat 20:00"}.`);
    if ((v === null && !empty) || !(await onSave(v))) setText(shown);
  };
  return <input aria-label={label} className={number ? "num" : "time"} value={text} inputMode={number ? "numeric" : undefined}
    onChange={(e) => setText(e.target.value)} onBlur={save} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />;
}

export function BriefView({ sc, rules, onBrief, fail }: {
  sc: Scenario; rules: Record<string, string>; onBrief: (sc: Scenario) => Promise<boolean>; fail: (m: string) => void;
}) {
  const [test, setTest] = useState<BriefTest | null>(null);
  const [failed, setFailed] = useState(false);
  const [again, setAgain] = useState(0);
  const [yaml, setYaml] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setTest(null);
    setFailed(false);
    post<BriefTest>("/api/test-brief", { scenario: sc }).then((t) => current && setTest(t), (e) => { if (current) { fail(e.message); setFailed(true); } });
    return () => { current = false; };
  }, [sc, again]);

  const apply = (f: Fix) => onBrief(withFact(sc, f.path, f.to));
  const set = (path: (string | number)[]) => (v: string | number | null) => onBrief(withFact(sc, path, v));
  const dead = test?.traps.filter((t) => t.status === "never") ?? [];

  return (
    <>
      <section className="panel">
        <h2>{sc.title}</h2>
        <p className="ask">{sc.brief}</p>
        <h3>Which rules does this brief really test?</h3>
        <p className="small">For each rule, code plans the work as early as it can, keeps every other rule and forgets this one. If that plan is still right, the brief cannot tell a good answer from a lucky one.</p>
        {failed ? <p>The test did not finish. <button onClick={() => { fail(""); setAgain(again + 1); }}>Test again</button></p> : !test ? <p>Trying every order and owner.</p> : !test.solvable ? (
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
            {" "}{dead.length ? `${dead.length} rule${dead.length > 1 ? "s test" : " tests"} nothing yet.`
              : test.traps.some((t) => t.status === "unknown") ? "Some rules could not be tested in the time allowed." : "Each rule in it can catch a mistake."}</p>
          <div className="scroll"><table className="traps">
            <thead><tr><th>Rule</th><th>Does the brief catch it?</th><th>What the forgetful plan gets wrong</th></tr></thead>
            <tbody>{test.traps.map((t) => (
              <tr key={t.rule} className={t.status}>
                <td>{t.title}</td>
                <td data-label="Does the brief catch it?"><b>{STATUS[t.status]}</b>{t.of > 0 && <small>{t.wrong} of {t.of} best plan{t.of > 1 ? "s" : ""} wrong</small>}</td>
                <td data-label="What the forgetful plan gets wrong">{t.text}{t.fix && <button className="main" onClick={() => apply(t.fix!)}>Set {t.fix.label} to {t.fix.to}</button>}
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
          <p className="small">Change a time or a number, then press Enter or leave the box. The answers are graded again.</p>
          <div className="scroll"><table className="facts">
            <thead><tr><th>Change</th><th>Work, min</th><th>Backout, min</th><th>Backup ready</th><th>Due</th><th>Who can do it</th><th>Approved by</th><th>Takes down</th><th>Needs up</th><th>After</th></tr></thead>
            <tbody>{sc.changes.map((c, i) => (
              <tr key={c.id}>
                <td><b>{c.id}</b> {c.title}<small>{c.must ? "has to happen" : "may be left out"}</small></td>
                <td data-label="Work, min"><Fact fail={fail} label={`${c.id} work minutes`} number value={c.minutes} onSave={set(["changes", i, "minutes"])} /></td>
                <td data-label="Backout, min"><Fact fail={fail} label={`${c.id} backout minutes`} number value={c.backout} onSave={set(["changes", i, "backout"])} /></td>
                <td data-label="Backup ready"><Fact fail={fail} label={`${c.id} backup ready`} empty value={c.backup_ready} onSave={set(["changes", i, "backup_ready"])} /></td>
                <td data-label="Due"><Fact fail={fail} label={`${c.id} due`} empty value={c.due} onSave={set(["changes", i, "due"])} /></td>
                <td data-label="Who can do it">{c.can_do.join(", ")}</td><td data-label="Approved by">{c.approved_by ?? ""}</td><td data-label="Takes down">{c.takes_down.join(", ")}</td><td data-label="Needs up">{c.uses.join(", ")}</td><td data-label="After">{c.after.join(", ")}</td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="scroll"><table className="facts clock">
            <thead><tr><th>Clock</th><th>From</th><th>To</th></tr></thead>
            <tbody>
              {sc.windows.map((w, i) => <tr key={i}><td>Change window</td>
                <td><Fact fail={fail} label="Window opens" value={w.opens} onSave={set(["windows", i, "opens"])} /></td>
                <td><Fact fail={fail} label="Window closes" value={w.closes} onSave={set(["windows", i, "closes"])} /></td></tr>)}
              {sc.freezes.map((f, i) => <tr key={`f${i}`}><td>{f.system} frozen<small>{f.reason}</small></td>
                <td><Fact fail={fail} label={`${f.system} freeze starts`} value={f.starts} onSave={set(["freezes", i, "starts"])} /></td>
                <td><Fact fail={fail} label={`${f.system} freeze ends`} value={f.ends} onSave={set(["freezes", i, "ends"])} /></td></tr>)}
              {sc.people.map((p, i) => <tr key={p.name}><td>{p.name} on shift</td>
                <td><Fact fail={fail} label={`${p.name} on shift from`} value={p.on} onSave={set(["people", i, "on"])} /></td>
                <td><Fact fail={fail} label={`${p.name} on shift to`} value={p.off} onSave={set(["people", i, "off"])} /></td></tr>)}
            </tbody>
          </table></div>
        </>}
      </section>
    </>
  );
}
