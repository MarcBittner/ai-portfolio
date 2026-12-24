import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Cases } from "./Cases";
import { Decision } from "./Decision";
import { Editor } from "./Editor";
import { Try } from "./Try";
import type { Design, Report, State, Summary, Version } from "./types";
import { Versions } from "./Versions";
import { nextVersion, readState, rollback } from "./view";

const KEY = "bot-change-desk";
const TABS = { decision: "Decisión", design: "Diseño", cases: "Conversaciones", try: "Probar", versions: "Versiones" };
type Tab = keyof typeof TABS;
const tabInUrl = (): Tab => { const t = location.hash.slice(1); return t in TABS ? t as Tab : "decision"; };

const fresh = async (): Promise<State> => {
  const d = await call<Pick<State, "published" | "draft" | "cases" | "settings">>("/api/sample");
  const first: Version = { name: "v14", design: d.published, note: "", at: "", summary: null, release: "" };
  return { published: d.published, draft: d.draft, cases: d.cases, settings: d.settings, versions: [first], live: "v14" };
};
const inputs = (s: State) => ({ published: s.published, draft: s.draft, cases: s.cases, settings: s.settings });

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [report, setReport] = useState<{ of: State; r: Report } | null>(null);
  const [tab, setTab] = useState<Tab>(tabInUrl);
  const [topic, setTopic] = useState("cobro_sobrepeso");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [working, setWorking] = useState(false);
  const saved = useRef("");

  const go = useCallback((t: Tab) => { if (t !== tabInUrl()) location.hash = t; setTab(t); scrollTo(0, 0); }, []);
  useEffect(() => {
    const back = () => setTab(tabInUrl());
    addEventListener("hashchange", back);
    return () => removeEventListener("hashchange", back);
  }, []);
  const save = useCallback((s: State) => {
    saved.current = JSON.stringify(s);
    try { localStorage.setItem(KEY, saved.current); } catch { /* private mode: the page still works until it is closed */ }
    setState(s);
  }, []);
  const reset = useCallback(async () => {
    try { save(await fresh()); setError(""); setTopic("cobro_sobrepeso"); } catch (e) { setError((e as Error).message); }
  }, [save]);

  useEffect(() => {
    let raw: string | null = null;
    try { raw = localStorage.getItem(KEY); } catch { /* storage is off */ }
    const old = readState(raw);
    if (old) { saved.current = raw!; setState(old); } else void reset();
    const other = (e: StorageEvent) => {
      const s = e.key === KEY ? readState(e.newValue) : null;
      if (s) { saved.current = e.newValue!; setState(s); setNotice("Cambiaste el bot en otra pestaña. Esta ya muestra lo mismo."); }
    };
    addEventListener("storage", other);
    return () => removeEventListener("storage", other);
  }, [reset]);

  useEffect(() => {
    if (!state) return;
    let stale = false;
    const t = setTimeout(() => {
      call<Report>("/api/evaluate", inputs(state))
        .then((r) => { if (!stale) { setReport({ of: state, r }); setError(""); } })
        .catch((e: Error) => { if (!stale) setError(e.message); });
    }, 120);
    return () => { stale = true; clearTimeout(t); };
  }, [state]);

  if (!state) return <main><p>{error || "Cargando el bot de ejemplo…"}</p>{error && <button onClick={() => void reset()}>Reintentar</button>}</main>;
  const next = nextVersion(state.versions);
  const current = report?.of === state;
  const busy = !current || working;
  const r = report?.r;
  // While a new result is on its way the old one may name conversations that are gone.
  const usable = r && r.cases.every((c) => state.cases.some((x) => x.id === c.id));
  const edit = (s: State) => { setNotice(""); save(s); };

  async function undo(key: string) {
    setWorking(true);
    try { edit({ ...state!, draft: await call<Design>("/api/revert", { published: state!.published, draft: state!.draft, key }) }); }
    catch (e) { setError((e as Error).message); }
    setWorking(false);
  }
  async function publish(note: string) {
    setWorking(true);
    try {
      const d = await call<{ design: Design; summary: Summary; release_note: string }>("/api/publish", { ...inputs(state!), version: next, note });
      const v: Version = { name: next, design: d.design, note, at: new Date().toISOString(), summary: d.summary, release: d.release_note };
      save({ ...state!, published: d.design, draft: d.design, live: next, versions: [...state!.versions, v] });
      go("versions");
      setNotice(`${next} está en vivo. Si algo sale mal, regresa a ${state!.live} desde aquí.`);
    } catch (e) { setError((e as Error).message); }
    setWorking(false);
  }
  const status = !r ? "" : !current ? "Calculando…" : r.verdict === "ready" ? "Se puede publicar" : r.verdict === "blocked" ? "No se publica" : "Sin cambios";

  return (
    <>
      <header className="top">
        <strong>Control de cambios del bot</strong>
        <nav aria-label="Pantallas">{(Object.keys(TABS) as Tab[]).map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => { go(t); setNotice(""); }}>{TABS[t]}</button>)}</nav>
        {status && <span className={`status ${current ? r!.verdict : ""}`} role="status">Borrador {next}: {status}</span>}
        <button className="reset" onClick={() => { setNotice(""); void reset().then(() => go("decision")); }}>Reiniciar ejemplo</button>
      </header>
      <main>
        {error && <p className="banner error" role="alert">{error} <button onClick={() => { setError(""); setState({ ...state }); }}>Reintentar</button></p>}
        {notice && <p className="banner" role="status">{notice} <button onClick={() => setNotice("")}>Cerrar</button></p>}
        {tab === "design" && <Editor draft={state.draft} cases={state.cases} report={r ?? null} topic={topic} onTopic={setTopic} onChange={(draft) => edit({ ...state, draft })} onError={setError} />}
        {tab === "try" && <Try state={state} next={next} onCases={(cases) => edit({ ...state, cases })} onNotice={setNotice} />}
        {tab === "versions" && <Versions state={state} onRollback={(v) => { const s = rollback(state, v, new Date().toISOString()); save(s); setNotice(`${s.live} está en vivo con el diseño de ${v.name}.`); }} />}
        {(tab === "decision" ? !usable : tab === "cases" && !r) && !error && <p>Repitiendo las conversaciones con los dos bots…</p>}
        {tab === "decision" && usable && <Decision state={state} report={r} next={next} busy={busy} onUndo={(k) => void undo(k)} onPublish={(n) => void publish(n)} onSettings={(settings) => edit({ ...state, settings })} />}
        {tab === "cases" && r && <Cases state={state} report={r} next={next} onCases={(cases) => edit({ ...state, cases })} onError={setError} onNotice={setNotice} />}
        <footer>Empresa, clientes, guías y precios inventados. Tu borrador vive en este navegador; el servidor calcula y no guarda nada.</footer>
      </main>
    </>
  );
}
