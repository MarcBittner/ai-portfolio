import { useState } from "react";
import type { Kind, Req, Workspace } from "./types";
import { KIND_NAMES, lines } from "./view";

interface Props { ws: Workspace; start: Req; action: string; save: (r: Req) => Promise<boolean>; cancel: () => void }

export function RequestForm({ ws, start, action, save, cancel }: Props) {
  const [f, setF] = useState({
    title: start.title, kind: start.kind as Kind, asked_by: start.asked_by ?? "", asked_clicks: String(start.asked_clicks ?? 0),
    pages: (start.pages ?? []).join("\n"), queries: (start.queries ?? []).join("\n"), searches: String(start.searches ?? 0),
    ai_answer: start.ai_answer ?? false, places: String(start.places ?? 2), dev: String(start.dev ?? 0), content: String(start.content ?? 0),
    wording: start.wording ?? "", needs: start.needs ?? [],
  });
  const [busy, setBusy] = useState(false);
  const set = (change: Partial<typeof f>) => setF({ ...f, ...change });
  const n = (v: string) => Number(v) || 0;
  const number = (key: "asked_clicks" | "searches" | "places" | "dev" | "content", label: string, max: number, step = "any") => (
    <label>{label}<input type="number" min={0} max={max} step={step} required value={f[key]} onChange={(e) => set({ [key]: e.target.value })} /></label>
  );
  const others = ws.requests.filter((r) => r.id !== start.id);

  return (
    <form className="fields" onSubmit={(e) => {
      e.preventDefault();
      if (busy) return;
      setBusy(true);
      void save({
        ...start, title: f.title, kind: f.kind, asked_by: f.asked_by, asked_clicks: n(f.asked_clicks), pages: lines(f.pages),
        queries: lines(f.queries), searches: n(f.searches), ai_answer: f.ai_answer, places: n(f.places), dev: n(f.dev),
        content: n(f.content), wording: f.wording, needs: f.needs,
      }).finally(() => setBusy(false));
    }}>
      <label className="wide">What is asked<input required maxLength={160} value={f.title} onChange={(e) => set({ title: e.target.value })} /></label>
      <label>Kind of work<select value={f.kind} onChange={(e) => set({ kind: e.target.value as Kind })}>
        {(Object.keys(KIND_NAMES) as Kind[]).map((k) => <option key={k} value={k}>{KIND_NAMES[k]}</option>)}</select></label>
      <label>Asked by<input maxLength={80} value={f.asked_by} onChange={(e) => set({ asked_by: e.target.value })} /></label>
      {number("asked_clicks", "Clicks promised a month", 1e9)}
      {number("dev", "Dev hours", 2000)}
      {number("content", "Content hours", 2000)}
      {(f.kind === "refresh" || f.kind === "merge") && number("places", "Places it should move up (0 to 5)", 5)}
      <label className="wide">{f.kind === "merge" ? "Pages, one a line. The first is kept, the others are retired" : "Pages, one address a line"}
        <textarea rows={3} value={f.pages} onChange={(e) => set({ pages: e.target.value })} placeholder="shop.quillfern.example/products/zinc" /></label>
      {f.kind === "new" && <>
        <label className="wide">Searches it should answer, one a line<textarea rows={2} value={f.queries} onChange={(e) => set({ queries: e.target.value })} /></label>
        {number("searches", "Searches a month", 1e9)}
        <label className="check"><input type="checkbox" checked={f.ai_answer} onChange={(e) => set({ ai_answer: e.target.checked })} /> An AI answer shows above the results</label>
      </>}
      <label className="wide">Proposed wording<textarea rows={2} maxLength={2000} value={f.wording} onChange={(e) => set({ wording: e.target.value })} /></label>
      <label className="wide">Needs this done first<select value={f.needs[0] ?? ""} onChange={(e) => set({ needs: e.target.value ? [e.target.value] : [] })}>
        <option value="">Nothing</option>{others.map((r) => <option key={r.id} value={r.id}>{r.id} {r.title}</option>)}</select></label>
      <div className="row wide"><button disabled={busy}>{busy ? "Ranking…" : action}</button><button type="button" className="plain" onClick={cancel}>Cancel</button></div>
    </form>
  );
}
