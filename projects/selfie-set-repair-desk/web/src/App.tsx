import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import BriefPanel from "./BriefPanel";
import Detail from "./Detail";
import { current, fresh, keyOf, load, noEdit, repliesFor, SAMPLES, save, standing, totals, type Decision, type Desk, type Edit } from "./desk";
import Message from "./Message";
import { judge, validDay, type Brief, type Measured, type Photo, type PhotoSet, type Tray } from "./rules";
import Timeline from "./Timeline";
import Trays from "./Trays";
import { askText, count, day, fixText, headline, labelSheet, usd, why, worth } from "./words";

const OWN = "own";
const MAX_FILES = 40, MAX_BYTES = 30 * 1024 * 1024;
const WORD = { pay: "Pay", ask: "Ask for", close: "Close", wait: "Measure" };
const DONE = { paid: "Approved", returned: "Sent back", closed: "Closed" };

const localNow = () => {
  const d = new Date(), off = -d.getTimezoneOffset(), p = (n: number) => String(Math.floor(Math.abs(n))).padStart(2, "0");
  return new Date(d.getTime() + off * 60000).toISOString().slice(0, 19) + (off < 0 ? "-" : "+") + p(off / 60) + ":" + p(off % 60);
};
const emptyOwn = (): PhotoSet => ({ id: "Your photos", birth: "", sent: localNow(), lang: "en", photos: [] });
const fromHash = () => { const h = location.hash.slice(1); return h === OWN || SAMPLES.some((s) => s.id === h) ? h : SAMPLES[0].id; };
const same = (a: Measured, b: Measured) => a.camera === b.camera && a.faces === b.faces && Math.abs(a.yaw - b.yaw) <= 2 && Math.abs(a.pitch - b.pitch) <= 2;

export default function App() {
  const [desk, setDesk] = useState<Desk>(load);
  const [id, setId] = useState(fromHash);
  const [own, setOwn] = useState<PhotoSet>(emptyOwn);
  const [again, setAgain] = useState<Record<string, Measured>>({});
  const [openNo, setOpenNo] = useState<number | null>(null);
  const [busy, setBusy] = useState("");
  const [say, setSay] = useState<{ for: string; text: string; bad?: boolean } | null>(null);
  const [briefNote, setBriefNote] = useState("");
  const run = useRef(0);

  useEffect(() => save(desk), [desk]);
  useEffect(() => {
    const go = () => { setId(fromHash()); setOpenNo(null); };
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);
  const show = (next: string) => { location.hash = next; };

  const isOwn = id === OWN, b = desk.brief;
  const sample = SAMPLES.find((s) => s.id === id)!, edit = desk.edits[id] ?? noEdit;
  const set = useMemo(() => (isOwn ? own : current(sample, edit, again)), [isOwn, own, sample, edit, again]);
  const ready = validDay(set.birth) && set.birth < set.sent.slice(0, 10);
  const v = useMemo(() => judge(ready ? set : { ...set, birth: "1980-01-01" }, b), [ready, set, b]);
  const t = useMemo(() => totals(desk), [desk]);
  const decided = standing(desk.decided[id], v);
  const note = say?.for === id ? say : null;

  const change = (f: (e: Edit) => Edit) => setDesk((d) => ({ ...d, edits: { ...d.edits, [id]: f(d.edits[id] ?? noEdit) } }));
  const changeBrief = (next: Brief) => {
    const moved = SAMPLES.flatMap((s) => {
      const c = current(s, desk.edits[s.id]), a = judge(c, b), z = judge(c, next);
      return keyOf(a) === keyOf(z) ? [] : [`Set ${s.id}: ${headline(a)} → ${headline(z)}`];
    });
    setBriefNote(moved.length ? moved.join("\n") : "No set changes its verdict.");
    setDesk((d) => ({ ...d, brief: next }));
  };
  const reset = () => {
    run.current++;
    own.photos.forEach((p) => URL.revokeObjectURL(p.url!));
    setDesk(fresh()); setOwn(emptyOwn()); setAgain({}); setOpenNo(null); setBusy(""); setSay(null); setBriefNote("");
    show(SAMPLES[0].id);
  };

  /** Measures a list one by one; stops quietly when the desk is reset meanwhile. */
  const measureAll = useCallback(async (list: { name: string; get: () => Promise<Blob> }[], each: (i: number, m: Measured) => void) => {
    const mine = ++run.current, failed: string[] = [];
    try {
      setBusy("Loading the face model, about 7 MB the first time…");
      const { measure } = await import("./measure");
      for (const [i, x] of list.entries()) {
        try {
          const m = await measure(await x.get());
          if (mine !== run.current) return null;
          each(i, m);
        } catch (e) {
          failed.push(`${x.name}: ${e instanceof Error && e.name === "Error" ? e.message : "could not be read."}`);
        }
        if (mine !== run.current) return null;
        setBusy(`Measured ${i + 1} of ${list.length} on this device…`);
      }
    } catch {
      failed.push("The measuring part of the page could not be loaded. Check the connection and try again.");
    }
    if (mine !== run.current) return null;
    setBusy("");
    return failed;
  }, []);
  const fetched = (url: string) => async () => {
    const r = await fetch(url);
    if (!r.ok) throw new Error("the photo could not be loaded.");
    return r.blob();
  };

  const replies = isOwn ? [] : repliesFor(sample, v.asks, edit);
  const loadReplies = async () => {
    const at = id, got: Photo[] = [];
    const failed = await measureAll(replies.map((r) => ({ name: r.file, get: fetched(r.url!) })), (i, m) => got.push({ ...replies[i], m }));
    if (!failed) return;
    setDesk((d) => {
      const e = d.edits[at] ?? noEdit, first = SAMPLES.find((s) => s.id === at)!.photos.length + e.added.length + 1;
      const news = got.filter((g) => !e.added.some((a) => a.url === g.url)).map((g, i) => ({ ...g, no: first + i }));
      return { ...d, edits: { ...d.edits, [at]: { ...e, added: [...e.added, ...news] } } };
    });
    setSay(failed.length ? { for: at, text: failed.join(" "), bad: true }
      : { for: at, text: `${count(got.length, "photo")} came in and ${got.length === 1 ? "was" : "were"} measured on this device. The set was judged again.` });
  };
  const measureAgain = async () => {
    const at = id, list = set.photos, got: Record<string, Measured> = {}, now: Record<number, Measured> = {};
    const failed = await measureAll(list.map((p) => ({ name: p.file, get: fetched(p.url!) })), (i, m) => { got[list[i].url!] = m; now[list[i].no] = m; });
    if (!failed) return;
    if (isOwn) setOwn((o) => ({ ...o, photos: o.photos.map((p) => (now[p.no] ? { ...p, m: now[p.no] } : p)) }));
    else setAgain((a) => ({ ...a, ...got }));
    const n = Object.keys(now).length, like = list.filter((p) => now[p.no] && same(p.m, now[p.no])).length;
    setSay({ for: at, bad: failed.length > 0, text: [`${count(n, "photo")} measured on this device. ${like} gave the same faces, camera date and head angle (within 2°) as before.`, ...failed].join(" ") });
  };
  const addOwn = async (tray: Tray, files: File[]) => {
    const room = Math.max(0, MAX_FILES - own.photos.length), fit = files.filter((f) => f.size <= MAX_BYTES).slice(0, room);
    const over = files.length - fit.length, sent = localNow();
    if (!files.length) return;
    let no = own.photos.reduce((n, p) => Math.max(n, p.no), 0);
    const failed = await measureAll(fit.map((f) => ({ name: f.name, get: async () => f })), (i, m) => {
      const p: Photo = { no: ++no, tray, file: fit[i].name, at: sent, m, url: URL.createObjectURL(fit[i]) };
      setOwn((o) => ({ ...o, sent, photos: [...o.photos, p] }));
    });
    if (!failed) return;
    if (over) failed.push(`${count(over, "file")} left out: at most ${MAX_FILES} photos of 30 MB each.`);
    setSay(failed.length ? { for: OWN, text: failed.join(" "), bad: true } : null);
  };
  const ownChange = (no: number, p: Partial<Photo>) => setOwn((o) => ({ ...o, photos: o.photos.map((q) => (q.no === no ? { ...q, ...p } : q)) }));

  const decide = (kind: Decision["kind"]) => setDesk((d) => ({ ...d, decided: { ...d.decided, [id]: { kind, key: keyOf(v) } } }));
  const undo = () => setDesk((d) => { const { [id]: _, ...rest } = d.decided; return { ...d, decided: rest }; });
  const nextOpen = SAMPLES.find((s) => s.id !== id && !standing(desk.decided[s.id], judge(current(s, desk.edits[s.id]), b)));
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + labelSheet(set, v, b)], { type: "text/csv" }));
    a.download = `labels-${isOwn ? "own" : id}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  };
  const opened = set.photos.find((p) => p.no === openNo);

  return (
    <>
      <header>
        <div>
          <h1>Selfie set repair desk</h1>
          <p>For whoever accepts or returns selfie sets in a face data project. It reads what each file really proves and finds the fewest photos to ask for.</p>
          <p>The five sample sets are invented. Start with set 2041 and press "Load the contributor's answer".</p>
        </div>
        <button type="button" onClick={reset}>Reset sample data</button>
      </header>
      <div className="desk">
        <nav aria-label="Sets">
          <h2>Sets to decide</h2>
          <ul>
            {SAMPLES.map((s) => {
              const q = judge(current(s, desk.edits[s.id], s.id === id ? again : {}), b), done = standing(desk.decided[s.id], q);
              return (
                <li key={s.id}><button type="button" aria-current={s.id === id} className={done ? "done" : q.state} onClick={() => show(s.id)}>
                  <b>Set {s.id}</b><span>{count(q.kept.length + q.out.length, "photo")}</span>
                  <em>{done ? DONE[done] : q.state === "pay" ? `Pay ${usd(q.cents)}` : q.state === "ask" ? `Ask for ${q.asks.length}` : WORD[q.state]}</em>
                </button></li>
              );
            })}
            <li><button type="button" aria-current={isOwn} className="own" onClick={() => show(OWN)}><b>Check your own photos</b><span>They stay on this device</span></button></li>
          </ul>
          <p className="sum">{t.open ? <>{count(t.open, "set")} open: {usd(t.payCents)} to pay for {count(t.payPhotos, "photo")}, {count(t.askPhotos, "photo")} to ask for, {t.close} to close.</> : "Every sample set is decided."}</p>
          <BriefPanel brief={b} change={changeBrief} note={briefNote} />
        </nav>

        <main>
          {isOwn && (
            <section className="ownbox">
              <h2>Your own photos</h2>
              <p>Use selfies you have at hand. They are measured in this browser. No photo is sent: this server has no address that takes one. A reload clears them.</p>
              <label>Date of birth <input type="date" value={own.birth} onChange={(e) => setOwn((o) => ({ ...o, birth: e.target.value }))} /></label>
              {!ready && <p className="note">{own.birth ? "This date of birth is not in the past." : "Enter the date of birth first. It decides which old photos may be used."}</p>}
            </section>
          )}
          {ready && (
            <section className={`verdict ${v.state}`} aria-live="polite">
              <p className="which">{isOwn ? "Your photos" : `Set ${id}, sent ${day(set.sent)}`}, {count(set.photos.length, "photo")}</p>
              <h2>{headline(v)}</h2>
              <p>{why(set, v, b)}</p>
              {v.asks.length > 0 && v.state === "ask" && <>
                <ol>{v.asks.map((a, i) => <li key={i}>{askText(a, v, b)}</li>)}</ol>
                <p>{worth(v, b)}</p></>}
              {v.erase.length > 0 && <p className="bad">Delete {v.erase.length === 1 ? "photo" : "photos"} {v.erase.map((p) => p.no).join(", ")}: the person was not {b.minAge} yet.</p>}
              <div className="bar">
                {replies.length > 0 && v.state === "ask" && <button type="button" className="main" disabled={!!busy} onClick={loadReplies}>Load the contributor's answer</button>}
                {!decided && v.state === "pay" && <button type="button" className="main" onClick={() => decide("paid")}>Approve and pay {usd(v.cents)}</button>}
                {!decided && v.state === "ask" && !isOwn && <button type="button" onClick={() => decide("returned")}>Mark as sent back</button>}
                {!decided && v.state === "close" && <button type="button" className="main" onClick={() => decide("closed")}>Close this set</button>}
                {decided && <><strong>{DONE[decided]}.</strong><button type="button" onClick={undo}>Undo</button>
                  {decided === "paid" && <button type="button" onClick={download}>Download the label sheet</button>}
                  {!isOwn && nextOpen && <button type="button" className="main" onClick={() => show(nextOpen.id)}>Next: set {nextOpen.id}</button>}</>}
              </div>
              {note && <p className={note.bad ? "bad" : "note"} role="status">{note.text}</p>}
              {busy && <p className="note" role="status">{busy}</p>}
            </section>
          )}
          {ready && <Timeline set={set} v={v} b={b} open={setOpenNo} />}
          {ready && v.fixes.length > 0 && <section className="fixes"><h3>Put right without asking</h3><ul>{v.fixes.map((f) => <li key={f.photo.no + f.code}>{fixText(f)}</li>)}</ul></section>}
          {ready && <Trays set={set} v={v} b={b} open={setOpenNo} own={isOwn ? { add: addOwn, change: ownChange, busy: !!busy } : undefined} />}
          {ready && set.photos.length > 0 && (
            <div className="bar again">
              <button type="button" disabled={!!busy} onClick={measureAgain}>Measure these photos again</button>
              {!isOwn && <p className="hint">The sample photos are rendered mannequins. They were measured beforehand by the same code that runs here.</p>}
            </div>
          )}
          {ready && v.state !== "wait" && set.photos.length > 0 && !v.minor && <Message key={id} v={v} b={b} lang={set.lang} />}
        </main>
      </div>
      {opened && ready && (
        <Detail key={opened.no} p={opened} v={v} b={b} close={() => setOpenNo(null)}
          takeOut={(out) => (isOwn ? ownChange(opened.no, { out }) : change((e) => ({ ...e, out: out ? [...e.out, opened.no] : e.out.filter((n) => n !== opened.no) })))}
          retype={(d) => (isOwn ? ownChange(opened.no, { typed: d || undefined }) : change((e) => ({ ...e, typed: { ...e.typed, [opened.no]: d } })))}
          drop={isOwn ? () => { URL.revokeObjectURL(opened.url!); setOpenNo(null); setOwn((o) => ({ ...o, photos: o.photos.filter((p) => p.no !== opened.no) })); } : undefined} />
      )}
    </>
  );
}
