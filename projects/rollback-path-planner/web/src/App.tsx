import { useCallback, useEffect, useRef, useState } from "react";
import { json, text } from "./api";
import FilesPane from "./FilesPane";
import Rehearse, { type Choice } from "./Rehearse";
import type { Advice, Check, Files, Option, Rehearsal, Sample, Settings } from "./types";
import { minutes } from "./view";

const choices = (o: Option): Choice[] =>
  (o.rehearsal?.steps ?? []).map((s) => ({ id: s.id, skip: false, sql: s.sql }));

export default function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [files, setFiles] = useState<Files>({});
  const [settings, setSettings] = useState<Settings>({});
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [picked, setPicked] = useState("press");
  const [plan, setPlan] = useState<Choice[]>([]);
  const [shown, setShown] = useState<Rehearsal | null>(null);
  const [checks, setChecks] = useState<Check[]>([]);
  const [tab, setTab] = useState<"way" | "files">("way");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);

  const show = useCallback((o: Option) => {
    turn.current += 1;
    setPicked(o.key);
    setPlan(choices(o));
    setShown(o.rehearsal);
    setChecks([]);
  }, []);

  const advise = useCallback(async (nextFiles: Files, nextSettings: Settings, key: string) => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const got = await json<Advice>("/api/advise", { files: nextFiles, settings: nextSettings });
      if (mine !== turn.current) return;
      setAdvice(got);
      show(got.options.find((o) => o.key === key) ?? got.options.find((o) => o.key === "press")!);
    } catch (e) {
      if (mine !== turn.current) return;
      setAdvice(null);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [show]);

  const reset = useCallback(async () => {
    setError("");
    try {
      const s = await json<Sample>("/api/sample");
      setSample(s);
      setFiles(s.files);
      setSettings({});
      await advise(s.files, {}, "press");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [advise]);

  useEffect(() => { void reset(); }, [reset]);

  const set = (name: string, value: string | number | boolean) => {
    const next = { ...settings, [name]: value };
    setSettings(next);
    void advise(files, next, picked);
  };

  const rehearse = async (next: Choice[]) => {
    const mine = ++turn.current;
    setPlan(next);
    setError("");
    try {
      const got = await json<{ rehearsal: Rehearsal; checks: Check[] }>("/api/rehearse",
        { files, settings, option: picked, steps: next });
      if (mine !== turn.current) return;
      setShown(got.rehearsal);
      setChecks(got.checks);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    }
  };

  const download = async () => {
    try {
      const body = await text("/api/runbook", { files, settings, option: picked, steps: plan });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([body], { type: "text/x-shellscript" }));
      link.download = "way-back.sh";
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const option = advice?.options.find((o) => o.key === picked);
  const best = advice?.options.find((o) => o.key === advice.recommended);
  const gaps = advice?.coverage.filter((c) => c.state !== "read" && c.state !== "not used") ?? [];

  return (
    <div className="page">
      <header className="top">
        <h1>Rollback path planner</h1>
        <nav>
          <button className={tab === "way" ? "tab on" : "tab"} onClick={() => setTab("way")}>Way back</button>
          <button className={tab === "files" ? "tab on" : "tab"} onClick={() => setTab("files")}>Release files</button>
        </nav>
        <button className="quiet" onClick={() => { setTab("way"); void reset(); }}>Reset sample data</button>
      </header>

      {error && <p className="error" role="alert">{error}</p>}

      {tab === "files" && sample && (
        <FilesPane files={files} layers={sample.layers} coverage={advice?.coverage ?? []} busy={busy}
          onChange={setFiles} onCheck={() => { setTab("way"); void advise(files, settings, picked); }} />
      )}

      {tab === "way" && !advice && !error && <p className="wait">Reading the release files…</p>}

      {tab === "way" && advice && (
        <>
          <section className="incident">
            <p className="what">
              Production has been throwing errors since the last release:{" "}
              {advice.facts.services.map((s, i) => (
                <span key={s.name}>{i > 0 && ", "}<b>{s.name}</b> {s.old} → {s.new} on {s.platform === "ecs" ? "ECS" : "Argo CD"}</span>
              ))}. The database is already migrated
              {advice.facts.migration && <> (<code>{advice.facts.migration}</code>)</>}
              {advice.facts.apps.length > 0 && <>, and app {advice.facts.apps.join(", ")} is on phones</>}.
              {advice.before.length > 0 && <> <b className="bad">{advice.before.length} statement{advice.before.length > 1 ? "s" : ""} of
                the running release already fail on this schema.</b></>}
            </p>
            <div className="inputs">
              <label>What is failing
                <select value={String(advice.settings.failing)} onChange={(e) => set("failing", e.target.value)}>
                  {!advice.failing_choices.includes(String(advice.settings.failing)) &&
                    <option value={String(advice.settings.failing)}>{String(advice.settings.failing) || "Not known"}</option>}
                  {advice.failing_choices.map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
              <label>Minutes to a tested hotfix
                <input type="number" min={0} max={10000} key={String(advice.settings.hotfix_minutes)}
                  defaultValue={Number(advice.settings.hotfix_minutes)}
                  onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
                  onBlur={(e) => {
                    const n = e.target.valueAsNumber;
                    if (Number.isFinite(n) && n >= 0 && n !== Number(advice.settings.hotfix_minutes)) set("hotfix_minutes", n);
                  }} />
              </label>
              <label className="tick">
                <input type="checkbox" checked={Boolean(advice.settings.strict_sql)}
                  onChange={(e) => set("strict_sql", e.target.checked)} />
                Strict SQL mode
              </label>
            </div>
          </section>

          <section className={busy ? "verdict dim" : "verdict"} aria-live="polite">
            <h2>{advice.headline.do}</h2>
            <p>{advice.headline.why}</p>
            {best && best.key !== picked && best.rehearsal &&
              <button className="main" onClick={() => show(best)}>Show the safe steps</button>}
            {gaps.length > 0 && (
              <p className="gap">Not fully checked: {gaps.map((g) => `${g.layer.toLowerCase()} (${g.note})`).join("; ")}.</p>
            )}
          </section>

          <div className="columns">
            <section className="ways">
              <h3>Ways out</h3>
              <ul>
                {advice.options.map((o) => (
                  <li key={o.key}>
                    <button className={o.key === picked ? "way on" : "way"} aria-pressed={o.key === picked} onClick={() => show(o)}>
                      <span className="line">
                        <b>{o.title}</b>
                        <span className={`mark ${o.verdict.split(/[ ,]/)[0]}`}>
                          {o.verdict === "breaks" ? "Breaks" : o.verdict === "not rehearsed" ? "Not rehearsed" :
                            o.verdict === "works" ? "Works" : "Works, not all checked"}
                        </span>
                      </span>
                      <span className="line small">
                        <span>{o.key === advice.recommended ? "Advised. " : ""}{o.reason}</span>
                        <span className="time">{minutes(o.minutes)}</span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
            {option && (
              <Rehearse key={`${picked}:${advice.options.length}`} option={option} rehearsal={shown} plan={plan} checks={checks}
                onPlan={(p) => void rehearse(p)} onDownload={() => void download()} request={{ files, settings }} />
            )}
          </div>
        </>
      )}
      <footer>Invented release, invented data. Your files stay in this browser tab and are not stored on the server.</footer>
    </div>
  );
}
