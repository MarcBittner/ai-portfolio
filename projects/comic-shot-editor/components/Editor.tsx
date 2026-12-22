"use client";

import Link from "next/link";
import { useState } from "react";
import { BUBBLES, CAST, LIMITS, MOODS, SETTINGS, SHOTS, nameOf, type Comic, type Panel } from "@/lib/model";
import { renderPanel } from "@/lib/render";
import type { Draft } from "@/lib/store";
import { review } from "@/lib/validate";

interface Notice { text: string; bad?: boolean; theirs?: Draft }

async function call(path: string, method: string, data?: unknown) {
  const res = await fetch(path, { method, body: data === undefined ? undefined : JSON.stringify(data) });
  return { status: res.status, data: await res.json() };
}

export function Editor({ initial, initialEpisodes }: { initial: Draft; initialEpisodes: number }) {
  const [revision, setRevision] = useState(initial.revision);
  const [comic, setComic] = useState<Comic>(initial.comic);
  const [dirty, setDirty] = useState(false);
  const [selected, setSelected] = useState(0);
  const [episodes, setEpisodes] = useState(initialEpisodes);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  const index = Math.min(selected, comic.panels.length - 1);
  const panel = comic.panels[index];
  const issues = review(comic);
  const blocked = issues.some((i) => i.level === "error");

  const change = (next: Comic) => { setComic(next); setDirty(true); };
  const patch = (p: Partial<Panel>) => change({ ...comic, panels: comic.panels.map((old, i) => (i === index ? { ...old, ...p } : old)) });
  const load = (d: Draft) => { setRevision(d.revision); setComic(d.comic); setDirty(false); };

  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    try { await work(); } catch { setNotice({ text: "The server did not answer. Try again.", bad: true }); }
    setBusy(false);
  };

  const save = () => run(async () => {
    const r = await call("/api/comic", "PUT", { baseRevision: revision, comic });
    if (r.status === 200) { load(r.data); setNotice({ text: `Saved as revision ${r.data.revision}.` }); }
    else if (r.status === 409) setNotice({ bad: true, theirs: r.data.current, text: `Save refused (409): your copy is revision ${revision}, the server has revision ${r.data.current.revision}. Nothing was overwritten.` });
    else setNotice({ text: r.data.error, bad: true });
  });

  const coWriter = () => run(async () => {
    const latest = (await call("/api/comic", "GET")).data as Draft;
    const theirs = { ...latest.comic, title: `${latest.comic.title.replace(/ \(co-writer cut\)$/, "")} (co-writer cut)`.slice(0, LIMITS.title) };
    const r = await call("/api/comic", "PUT", { baseRevision: latest.revision, comic: theirs });
    setNotice({ text: r.status === 200 ? `A co-writer saved revision ${r.data.revision} from another window. Your screen still holds revision ${revision}. Change a line, then press Save draft.` : r.data.error });
  });

  const publish = () => run(async () => {
    const r = await call("/api/comic/publish", "POST", { revision });
    if (r.status === 201) { setEpisodes(r.data.episode.number); setNotice({ text: `Episode ${r.data.episode.number} published.` }); }
    else if (r.status === 200) setNotice({ text: `Revision ${revision} is already episode ${r.data.episode.number}. No duplicate was made.` });
    else setNotice({ text: r.data.error, bad: true, theirs: r.data.current });
  });

  const reset = () => run(async () => {
    load((await call("/api/comic/reset", "POST")).data);
    setEpisodes(0); setSelected(0); setNotice({ text: "Sample comic restored." });
  });

  const addPanel = () => {
    const id = `p${Date.now().toString(36)}`;
    change({ ...comic, panels: [...comic.panels, { id, shot: "medium", setting: panel?.setting ?? SETTINGS[0], cast: [{ who: "mika", mood: "calm" }], lines: [] }] });
    setSelected(comic.panels.length);
  };
  const move = (by: number) => {
    const panels = [...comic.panels];
    [panels[index], panels[index + by]] = [panels[index + by], panels[index]];
    change({ ...comic, panels });
    setSelected(index + by);
  };
  const remove = () => change({ ...comic, panels: comic.panels.filter((_, i) => i !== index) });

  const toggle = (who: Panel["cast"][number]["who"]) => patch({
    cast: panel.cast.some((a) => a.who === who) ? panel.cast.filter((a) => a.who !== who) : [...panel.cast, { who, mood: "calm" }],
  });

  return (
    <main>
      <h1>Comic Shot Editor</h1>
      <p className="muted">Make a web comic without drawing: pick the camera shot, the scene, who is in it and what they say. The story and characters are invented.</p>
      <div className="bar">
        <input type="text" aria-label="Episode title" value={comic.title} maxLength={LIMITS.title} onChange={(e) => change({ ...comic, title: e.target.value })} />
        <span className="muted">revision {revision}{dirty ? ", unsaved changes" : ""}</span>
        <button className="primary" onClick={save} disabled={busy || !dirty}>Save draft</button>
        <button className="primary" onClick={publish} disabled={busy || dirty || blocked}>Publish episode</button>
        <Link href="/read">Open reader ({episodes} published)</Link>
        <button onClick={coWriter} disabled={busy}>Simulate a co-writer</button>
        <button onClick={reset} disabled={busy}>Reset sample comic</button>
      </div>
      {notice && (
        <div className={notice.bad ? "notice bad" : "notice"} role="status">
          {notice.text}{" "}
          {notice.theirs && <button onClick={() => { load(notice.theirs!); setNotice({ text: `Loaded revision ${notice.theirs!.revision}.` }); }}>Load their version</button>}
        </div>
      )}
      <div className="grid">
        <section className="card">
          <h2>Shots</h2>
          <div className="strip">
            {comic.panels.map((p, i) => (
              <button key={p.id} className="art" aria-label={`Panel ${i + 1}`} aria-pressed={i === index} onClick={() => setSelected(i)} dangerouslySetInnerHTML={{ __html: renderPanel(p, `Panel ${i + 1} thumbnail`) }} />
            ))}
          </div>
          <div className="bar"><button onClick={addPanel} disabled={comic.panels.length >= LIMITS.panels}>Add panel</button></div>
        </section>
        <section className="card">
          {panel ? <div className="art" data-testid="stage" dangerouslySetInnerHTML={{ __html: renderPanel(panel, `Panel ${index + 1} preview`) }} /> : <p>No panels yet.</p>}
          <h2 style={{ marginTop: 12 }}>Editor checks</h2>
          {issues.length ? <ul className="issues">{issues.map((i, n) => <li key={n} className={i.level}>{i.message}</li>)}</ul> : <p>Ready to publish.</p>}
        </section>
        {panel && (
          <section className="card">
            <h2>Panel {index + 1}</h2>
            <div className="field"><span>Shot</span>{SHOTS.map((s) => <button key={s} aria-pressed={panel.shot === s} onClick={() => patch({ shot: s })}>{s}</button>)}</div>
            <div className="field"><span>Scene</span>
              <select aria-label="Scene" value={panel.setting} onChange={(e) => patch({ setting: e.target.value as Panel["setting"] })}>{SETTINGS.map((s) => <option key={s}>{s}</option>)}</select>
            </div>
            {CAST.map((c) => {
              const actor = panel.cast.find((a) => a.who === c.id);
              return (
                <div className="field" key={c.id}>
                  <span>{c.name}</span>
                  <button aria-pressed={!!actor} disabled={!actor && panel.cast.length >= LIMITS.cast} onClick={() => toggle(c.id)}>{actor ? "In shot" : "Add"}</button>
                  {actor && <select aria-label={`${c.name} mood`} value={actor.mood} onChange={(e) => patch({ cast: panel.cast.map((a) => (a.who === c.id ? { ...a, mood: e.target.value as typeof a.mood } : a)) })}>{MOODS.map((m) => <option key={m}>{m}</option>)}</select>}
                </div>
              );
            })}
            {panel.lines.map((l, n) => {
              const set = (p: Partial<typeof l>) => patch({ lines: panel.lines.map((old, i) => (i === n ? { ...old, ...p } : old)) });
              return (
                <div className="field" key={n}>
                  <select aria-label={`Line ${n + 1} speaker`} value={l.who} onChange={(e) => set({ who: e.target.value as typeof l.who })}>{CAST.map((c) => <option key={c.id} value={c.id}>{nameOf(c.id)}</option>)}</select>
                  <select aria-label={`Line ${n + 1} bubble`} value={l.kind} onChange={(e) => set({ kind: e.target.value as typeof l.kind })}>{BUBBLES.map((b) => <option key={b}>{b}</option>)}</select>
                  <button onClick={() => patch({ lines: panel.lines.filter((_, i) => i !== n) })}>Remove line</button>
                  <input type="text" aria-label={`Line ${n + 1} text`} value={l.text} maxLength={LIMITS.text} onChange={(e) => set({ text: e.target.value })} />
                </div>
              );
            })}
            <div className="bar">
              <button onClick={() => patch({ lines: [...panel.lines, { who: panel.cast[0]?.who ?? "mika", kind: "speech", text: "New line" }] })} disabled={panel.lines.length >= LIMITS.lines}>Add line</button>
              <button onClick={() => move(-1)} disabled={index === 0}>Move earlier</button>
              <button onClick={() => move(1)} disabled={index === comic.panels.length - 1}>Move later</button>
              <button onClick={remove}>Delete panel</button>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
