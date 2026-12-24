import { useState } from "react";
import { checkRequest, parsePages, parseTerms } from "./engine/csv";
import { changesWording, KINDS } from "./engine/forecast";
import { TEAMS } from "./engine/plan";
import type { Kind, Team, WorkRequest } from "./engine/types";

const DAYS: Record<Team, string> = { dev: "Developer days", content: "Content days", seo: "SEO days" };

export function RequestForm({ start, label, onSave, onCancel }: { start?: WorkRequest; label: string; onSave: (r: WorkRequest) => void; onCancel: () => void }) {
  const [v, setV] = useState({
    title: start?.title ?? "", from: start?.from ?? "", kind: start?.kind ?? ("refresh" as Kind), pages: start?.pages.map((p) => `https://${p}`).join("\n") ?? "", wording: start?.wording ?? "", sells: start?.sells ?? false,
    dev: String(start?.days.dev ?? 0), content: String(start?.days.content ?? 1), seo: String(start?.days.seo ?? 0.5), terms: start?.terms.map((t) => `${t.query}: ${t.searches}`).join("\n") ?? "",
  });
  const [error, setError] = useState("");
  const set = (x: Partial<typeof v>) => setV({ ...v, ...x });
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const day = (s: string) => (s.trim() === "" ? NaN : Number(s));
      const r: WorkRequest = {
        id: start?.id ?? `n${Date.now()}`, title: v.title.trim(), from: v.from.trim(), kind: v.kind, pages: parsePages(v.pages), wording: v.wording.trim(), sells: v.sells,
        days: { dev: day(v.dev), content: day(v.content), seo: day(v.seo) }, terms: v.kind === "new" ? parseTerms(v.terms) : [], pinned: start?.pinned ?? false,
      };
      const why = checkRequest(r);
      if (why) throw new Error(why);
      onSave(r);
    } catch (x) { setError((x as Error).message); }
  };
  return (
    <form onSubmit={submit}>
      <label className="wide">Request<input value={v.title} maxLength={140} onChange={(e) => set({ title: e.target.value })} /></label>
      <label>Asked by<input value={v.from} maxLength={60} onChange={(e) => set({ from: e.target.value })} /></label>
      <label>Kind of work<select value={v.kind} onChange={(e) => set({ kind: e.target.value as Kind })}>{Object.entries(KINDS).map(([k, d]) => <option key={k} value={k}>{d.name}</option>)}</select></label>
      <label className="wide">{v.kind === "new" ? "Address of the new page" : "Pages, one address per line"}<textarea rows={2} value={v.pages} onChange={(e) => set({ pages: e.target.value })} /></label>
      {v.kind === "new" && <label className="wide">Searches it should answer, one per line, such as "search words: 1200"<textarea rows={3} value={v.terms} onChange={(e) => set({ terms: e.target.value })} /></label>}
      {changesWording(v.kind) && <label className="wide">Planned headline or claim<input value={v.wording} maxLength={300} onChange={(e) => set({ wording: e.target.value })} /></label>}
      {TEAMS.map((t) => <label key={t}>{DAYS[t]}<input type="number" min={0} max={30} step={0.5} value={v[t]} onChange={(e) => set({ [t]: e.target.value })} /></label>)}
      <label className="check"><input type="checkbox" checked={v.sells} onChange={(e) => set({ sells: e.target.checked })} /> The page links to a product</label>
      {error && <p className="error wide" role="alert">Not ranked: {error}</p>}
      <div className="tools wide"><button className="primary">{label}</button><button type="button" onClick={onCancel}>Cancel</button></div>
    </form>
  );
}
