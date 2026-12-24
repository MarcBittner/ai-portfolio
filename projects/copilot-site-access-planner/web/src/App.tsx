import { useEffect, useMemo, useState } from "react";
import { Bench } from "./Bench";
import { Export } from "./Export";
import { Handover } from "./Handover";
import { RulesPage } from "./RulesPage";
import { advise, ASSUME, closed, CONTROLS, evaluate, people, type Advice, type Assumptions, type Context, type Control, type Evaluation } from "./engine/plan";
import type { Run } from "./engine/rehearse";
import { SAMPLE, SAMPLE_NEWER } from "./engine/sample";
import { expand, parseTenant, type Tenant } from "./engine/tenant";
import { CONTROL, count, list, sameSet, status } from "./words";

type Saved = {
  wave: string; days: number; lookback: number; assume: Assumptions; answers: Context["answers"];
  plans: Record<string, Control[]>; onNewer: boolean;
};
const KEY = "site-access-plan-1";
const FRESH: Saved = { wave: "Analysis Divisions", days: 14, lookback: 90, assume: ASSUME, answers: {}, plans: {}, onNewer: false };
const sample = parseTenant(SAMPLE).tenant!, sampleNewer = parseTenant(SAMPLE_NEWER).tenant!;

const biggestGroup = (t: Tenant) => [...t.groups].sort((a, b) => expand(t, b.name).size - expand(t, a.name).size)[0].name;

function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Partial<Saved> | null;
    if (!s) return FRESH;
    const day = (v: unknown, d: number) => (typeof v === "number" && v >= 0 && v <= 999 ? v : d);
    const plans = Object.fromEntries(Object.entries(s.plans ?? {}).filter(([k]) => sample.sites.some((x) => x.name === k))
      .map(([k, v]) => [k, CONTROLS.filter((c) => Array.isArray(v) && v.includes(c))]));
    return {
      wave: sample.groups.some((g) => g.name === s.wave) ? s.wave! : FRESH.wave, days: day(s.days, 14), lookback: day(s.lookback, 90),
      assume: Object.fromEntries(Object.entries(ASSUME).map(([k, v]) => [k, day(s.assume?.[k as keyof Assumptions], v)])) as Assumptions,
      answers: Object.fromEntries(Object.entries(s.answers ?? {}).filter(([, v]) => v === "keep" || v === "cut")), plans, onNewer: s.onNewer === true,
    };
  } catch { return FRESH; }
}

const TABS = [["sites", "Sites"], ["handover", "Rehearse and hand over"], ["export", "Your own export"], ["rules", "Rules and assumptions"]] as const;
type Tab = (typeof TABS)[number][0];
/** The page is in the address, so that back, forward and reload stay inside the app. */
const tabNow = (): Tab => TABS.find(([k]) => k === location.hash.slice(1))?.[0] ?? "sites";

export type SiteView = { name: string; advice: Advice; chosen: Evaluation; advised: Evaluation; stopgapFor: Evaluation | null };

export function Days({ value, set, label, max = 365 }: { value: number; set: (n: number) => void; label: string; max?: number }) {
  return (
    <input type="number" aria-label={label} min={0} max={max} value={value}
      onChange={(e) => set(Math.min(max, Math.max(0, Math.round(Number(e.target.value) || 0))))} />
  );
}

export function App() {
  const [s, setS] = useState<Saved>(load);
  const [own, setOwn] = useState<{ tenant: Tenant; newer: Tenant | null } | null>(null);
  const [tab, show] = useState<Tab>(tabNow);
  const [text, setText] = useState(SAMPLE);
  useEffect(() => {
    const back = () => show(tabNow());
    window.addEventListener("hashchange", back);
    return () => window.removeEventListener("hashchange", back);
  }, []);
  const setTab = (t: Tab) => { show(t); if (tabNow() !== t) location.hash = t; window.scrollTo(0, 0); };
  const [picked, setPicked] = useState("");
  const [run, setRun] = useState<{ run: Run; onNewer: boolean } | null>(null);

  const tenant = own ? own.tenant : s.onNewer ? sampleNewer : sample;
  const newer = own ? own.newer : s.onNewer ? null : sampleNewer;
  useEffect(() => { if (!own) try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* private window: the plan lives until the tab closes */ } }, [s, own]);

  const ctx: Context = useMemo(
    () => ({ wave: s.wave, days: s.days, lookback: s.lookback, assume: s.assume, answers: s.answers }),
    [s.wave, s.days, s.lookback, s.assume, s.answers]);
  const patch = (p: Partial<Saved>) => { setRun(null); setS((x) => ({ ...x, ...p })); };

  const advice = useMemo(() => new Map(tenant.sites.map((x) => [x.name, advise(tenant, x.name, ctx)])), [tenant, ctx]);
  const views: SiteView[] = useMemo(() => tenant.sites.map((x) => {
    const a = advice.get(x.name)!, chosen = evaluate(tenant, x.name, s.plans[x.name] ?? [], ctx);
    return {
      name: x.name, advice: a, chosen, advised: a.stopgap ?? a.final,
      stopgapFor: a.stopgap && sameSet(chosen.controls, a.stopgap.controls) ? a.final : null,
    };
  }), [tenant, ctx, advice, s.plans]);

  const site = views.find((v) => v.name === picked) ?? views[0];
  const setPlan = (name: string, controls: Control[]) => patch({ plans: { ...s.plans, [name]: controls } });
  const adviseAll = () => patch({ plans: Object.fromEntries(views.map((v) => [v.name, v.advised.controls])) });
  const adopted = views.every((v) => sameSet(v.chosen.controls, v.advised.controls));

  const waveSize = [...expand(tenant, ctx.wave)].filter((p) => tenant.people.find((x) => x.name === p)?.kind === "member").length;
  const wrongToday = people(views.flatMap((v) => v.advice.today.copilotLeaks)).length;
  const stillOpen = views.filter((v) => !closed(v.chosen)), late = views.filter((v) => closed(v.chosen) && !closed(v.advice.today) && v.chosen.lead > ctx.days);
  const locks = people(views.flatMap((v) => v.chosen.cutOff));
  const blocking = views.filter((v) => !closed(v.advice.today));
  const never = blocking.filter((v) => v.advice.earliest === null);
  const earliest = Math.max(0, ...blocking.map((v) => v.advice.earliest ?? 0));
  const stopgaps = views.filter((v) => v.stopgapFor);
  const chosenAny = views.some((v) => v.chosen.controls.length);
  const go = !stillOpen.length && !late.length && !locks.length;
  const lastDay = Math.max(0, ...views.filter((v) => !closed(v.advice.today)).map((v) => v.chosen.lead));

  const replan = () => {
    if (!newer) return;
    const wave = newer.groups.some((g) => g.name === s.wave) ? s.wave : biggestGroup(newer);
    const plans = Object.fromEntries(newer.sites.map((x) => { const a = advise(newer, x.name, { ...ctx, wave }); return [x.name, (a.stopgap ?? a.final).controls]; }));
    if (own) setOwn({ tenant: newer, newer: null });
    patch(own ? { plans, wave } : { plans, wave, onNewer: true });
  };
  const loadOwn = (t: Tenant) => {
    setOwn({ tenant: t, newer: null });
    setPicked("");
    patch({ wave: t.groups.some((g) => g.name === s.wave) ? s.wave : biggestGroup(t), plans: {}, answers: {} });
    setTab("sites");
  };
  const loadNewer = (t: Tenant) => { setOwn({ tenant, newer: t }); setRun(null); setTab("handover"); };
  // On a phone the site's details are far below the list, so choosing a site goes there.
  const pick = (name: string) => {
    setPicked(name);
    if (matchMedia("(max-width: 640px)").matches) requestAnimationFrame(() => document.querySelector(".bench")?.scrollIntoView());
  };
  const reset = () => { setOwn(null); setPicked(""); setText(SAMPLE); patch(FRESH); setTab("sites"); };

  return (
    <>
      <header>
        <div className="brand"><h1>Copilot site access planner</h1><p>Clear SharePoint and OneDrive oversharing before Copilot goes live: which control closes each site without locking out its team.</p></div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <nav aria-label="Pages">
        {TABS.map(([k, n]) => (
          <button key={k} aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)}>{n}</button>
        ))}
      </nav>
      <main>
        {tab === "sites" && (
          <>
            <section className="setup">
              <label>Rollout wave
                <select value={s.wave} onChange={(e) => patch({ wave: e.target.value })}>
                  {tenant.groups.map((g) => <option key={g.name} value={g.name}>{g.name} ({expand(tenant, g.name).size})</option>)}
                </select>
              </label>
              <label>Licenses go on in (days)<Days label="Licenses go on in (days)" value={s.days} set={(days) => patch({ days })} /></label>
              <label>Works there if used in the last (days)<Days label="Works there if used in the last (days)" value={s.lookback} max={999} set={(lookback) => patch({ lookback })} /></label>
              {own && <p className="muted">Planning on the export you loaded. A reload brings the sample back.</p>}
            </section>

            <section className={`verdict ${go ? "good" : "bad"}`} aria-live="polite">
              <div>
                <h2>{go && !blocking.length ? "This wave can start" : go ? `Ready on day ${lastDay}` : "Not ready to switch on"}</h2>
                {go && !blocking.length ? <p>No sensitive file reaches the wrong person in {ctx.wave} through Copilot.</p>
                  : !chosenAny ? <p>Today Copilot would answer <b>{wrongToday} of {waveSize}</b> people in {ctx.wave} from files that are not meant for them, on {count(blocking.length, "site")}.</p>
                  : go ? <p>Copilot answers nobody in {ctx.wave} from a file not meant for them, and no team member is locked out.</p>
                  : <p>{[
                      stillOpen.length ? `Still open: ${list(stillOpen.map((v) => v.name))}.` : "",
                      late.length ? `Closed too late for day ${ctx.days}: ${list(late.map((v) => `${v.name} (day ${v.chosen.lead})`))}.` : "",
                      locks.length ? `Locked out of their own work: ${list(locks)}.` : "",
                    ].filter(Boolean).join(" ")}</p>}
                {blocking.length > 0 && ctx.days < earliest && <p><b>Day {ctx.days} cannot be met.</b> {list(blocking.filter((v) => (v.advice.earliest ?? 999) > ctx.days).map((v) => v.name))} cannot be closed before day {earliest}. Move the date to day {earliest}, or start with a wave that cannot reach it.</p>}
                {never.length > 0 && <p>No control here closes {list(never.map((v) => v.name))}. Someone in its team list does not belong there, or the files must move.</p>}
                {go && stopgaps.length > 0 && <p>{count(stopgaps.length, "site")} on a stopgap: {list(stopgaps.map((v) => `${v.name} (real fix day ${v.stopgapFor!.lead})`))}.</p>}
              </div>
              <div className="act">
                {!adopted && <button className="main" onClick={adviseAll}>Use the advice on every site</button>}
                {adopted && chosenAny && <button className="main" onClick={() => setTab("handover")}>Go to the rehearsal</button>}
              </div>
            </section>

            <div className="scroll">
              <table className="sites cards">
                <thead><tr><th>Site</th><th>Sensitive files that would come out</th><th>Wrong people Copilot answers today</th><th>Your controls</th><th>Result</th></tr></thead>
                <tbody>
                  {views.map((v) => {
                    const st = status(v.advice.today, v.chosen, ctx.days), leaks = v.advice.today.copilotLeaks;
                    const what = [...new Set(leaks.map((l) => tenant.files.find((f) => f.site === v.name && f.path === l.path)!.sensitive))];
                    return (
                      <tr key={v.name} className={v.name === site.name ? "on" : ""} onClick={() => pick(v.name)}>
                        <td><button className="link" aria-pressed={v.name === site.name}>{v.name}</button></td>
                        <td data-label="Sensitive files that would come out">{what.length ? list(what, 2) : "None"}</td>
                        <td data-label="Wrong people Copilot answers today" className="num">{people(leaks).length || "0"}</td>
                        <td data-label="Your controls">{v.chosen.controls.length ? v.chosen.controls.map((c) => CONTROL[c].name).join(" + ") : v.advised.controls.length ? "None yet" : "None needed"}
                          {!sameSet(v.chosen.controls, v.advised.controls) && v.chosen.controls.length > 0 && <span className="hint">Differs from the advice</span>}
                          {v.stopgapFor && <span className="hint">Stopgap until day {v.stopgapFor.lead}</span>}</td>
                        <td data-label="Result"><span className={`tag ${st.tone}`}>{st.text}</span></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <Bench key={site.name} tenant={tenant} ctx={ctx} view={site} setPlan={(c) => setPlan(site.name, c)}
              answer={(k, v) => patch({ answers: { ...s.answers, [k]: v } })} />
          </>
        )}
        {tab === "handover" && <Handover tenant={tenant} newer={newer} ctx={ctx} views={views} run={run} setRun={setRun} replan={replan} toSites={() => setTab("sites")} own={!!own} />}
        {tab === "export" && <Export text={text} setText={setText} loadOwn={loadOwn} loadNewer={loadNewer} />}
        {tab === "rules" && <RulesPage assume={s.assume} set={(assume) => patch({ assume })} />}
      </main>
      <footer>Invented data unless you load your own. An export you load stays in this browser tab: this page has nowhere to send it. No language model is used.</footer>
    </>
  );
}
