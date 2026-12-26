import type { FeatureCollection } from "geojson";
import { useCallback, useEffect, useMemo, useState } from "react";
import { call } from "./api";
import { Composer } from "./Composer";
import { MapView } from "./MapView";
import { Panel } from "./Panel";
import { ReleaseCheck } from "./ReleaseCheck";
import type { Decision, Note, Reading, Settings, Start, TestNote, Work } from "./types";
import { records, report, stateText, type Done } from "./view";

type Saved = { own: Note[]; work: Record<string, Work>; added: TestNote[]; settings: Settings; map: FeatureCollection | null };
export type Look = { test: TestNote; settings: Settings; plan: string };
const KEY = "crew-note-map-pin-1";
const NONE: Work = { answers: [], dropped: [] };

function load(settings: Settings): Saved {
  const fresh = { own: [], work: {}, added: [], settings, map: null };
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return kept && Array.isArray(kept.own) && kept.work && kept.settings ? { ...fresh, ...kept } : fresh;
  } catch {
    return fresh;
  }
}

const here = (): "notes" | "release" => (location.hash === "#release" ? "release" : "notes");

export function App() {
  const [start, setStart] = useState<Start>();
  const [saved, setSaved] = useState<Saved>();
  const [tab, setTab] = useState(here);
  const [open, setOpen] = useState("1");
  const [look, setLook] = useState<Look | null>(null);
  const [writing, setWriting] = useState(false);
  const [spot, setSpot] = useState<{ lon: number; lat: number } | null>(null);
  const [only, setOnly] = useState<number | null>(null);
  const [readings, setReadings] = useState<Record<string, Reading>>({});
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [error, setError] = useState("");
  const [again, setAgain] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    setError("");
    call<Start>("/api/start", undefined, stop.signal).then((s) => {
      setStart({ ...s, notes: s.notes.map((n) => ({ ...n, id: String(n.id) })) });
      setSaved((old) => old ?? load(s.settings));
    }).catch((e) => stop.signal.aborted || setError(e.message));
    return () => stop.abort();
  }, [again]);

  useEffect(() => {
    if (saved) try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* A full or closed store only costs the reload. */ }
  }, [saved]);

  const map = saved?.map ?? start?.network;
  const notes = useMemo(() => (saved?.map ? saved.own : [...(start?.notes ?? []), ...(saved?.own ?? [])]), [start, saved?.map, saved?.own]);
  const shown: Note | undefined = look ? { id: `test-${look.test.id}`, text: look.test.text, fix: look.test.fix }
    : notes.find((n) => n.id === open) ?? notes[0];

  const jobs = useMemo(() => {
    if (!saved || !map) return [];
    const all = notes.map((n) => ({ note: n, work: saved.work[n.id] ?? NONE, settings: saved.settings }));
    if (look && shown) all.push({ note: shown, work: NONE, settings: look.settings });
    return all.map((j) => ({ ...j, areas: j.note.id === shown?.id,
      key: JSON.stringify([j.note.id, j.note.text, j.note.fix, j.work, j.settings, Boolean(saved.map)]) }));
  }, [notes, saved, look, shown?.id, map]);

  useEffect(() => {
    if (!saved) return;
    const stop = new AbortController();
    const network = saved.map ?? undefined;
    const run = async (j: (typeof jobs)[number]) => {
      const read = JSON.stringify([j.note.text, Boolean(saved.map)]);
      let reading = readings[read];
      if (!reading) {
        reading = await call<Reading>("/api/read", { text: j.note.text, network }, stop.signal);
        setReadings((r) => ({ ...r, [read]: reading }));
      }
      const decision = await call<Decision>("/api/decide",
        { reading, fix: j.note.fix, settings: j.settings, ...j.work, areas: j.areas, network }, stop.signal);
      setDecisions((d) => ({ ...d, [j.key]: decision }));
    };
    const waiting = jobs.filter((j) => !decisions[j.key] || (j.areas && !decisions[j.key].areas));
    if (waiting.length) {
      waiting.sort((a, b) => Number(b.areas) - Number(a.areas));
      setError("");
      Promise.all(waiting.map(run)).catch((e) => stop.signal.aborted || setError(e.message));
    }
    return () => stop.abort();
  }, [jobs, again]);

  const decisionOf = (id: string) => decisions[jobs.find((j) => j.note.id === id)?.key ?? ""];
  const readingOf = (n: Note) => readings[JSON.stringify([n.text, Boolean(saved?.map)])];
  const edit = useCallback((change: (s: Saved) => Partial<Saved>) => setSaved((s) => s && { ...s, ...change(s) }), []);

  // The browser's back button moves between the two views and does not leave the page.
  useEffect(() => {
    const moved = () => { setTab(here()); setLook(null); setOnly(null); };
    window.addEventListener("popstate", moved);
    return () => window.removeEventListener("popstate", moved);
  }, []);
  const go = (to: "notes" | "release") => {
    if (to !== tab) history.pushState(null, "", to === "release" ? "#release" : location.pathname);
    setTab(to); setLook(null);
  };

  const select = (id: string) => { setOpen(id); setLook(null); setWriting(false); setOnly(null); };
  const reset = () => {
    if (!start) return;
    setSaved({ own: [], work: {}, added: [], settings: start.settings, map: null });
    setDecisions({}); setReadings({}); go("notes"); select("1"); setSpot(null); setError("");
  };

  if (!start || !saved || !map)
    return <main className="wait">{error ? <><p>{error}</p><button onClick={() => setAgain((n) => n + 1)}>Try again</button></>
      : <p>Loading the crew notes.</p>}</main>;

  const work = (shown && !look && saved.work[shown.id]) || NONE;
  const setWork = (w: Work) => { if (shown) edit((s) => ({ work: { ...s.work, [shown.id]: w } })); setOnly(null); };
  const done: Done[] = notes.flatMap((n) => {
    const reading = readingOf(n), decision = decisionOf(n.id);
    return reading && decision ? [{ note: n, reading, decision, work: saved.work[n.id] ?? NONE }] : [];
  });
  const pins = done.filter((d) => d.decision.asset);
  const next = notes.find((n) => n.id !== shown?.id && decisionOf(n.id) && !decisionOf(n.id).asset);
  const decision = shown && decisionOf(shown.id);
  const canAdd = !look && !saved.map && decision?.asset && (work.answers.length > 0 || work.dropped.length > 0);
  const isAdded = shown && saved.added.some((a) => a.text === shown.text);

  return (
    <div>
      <header>
        <div>
          <h1>Which asset did the crew mean?</h1>
          <p>For the operations desk that turns voice notes from the field into pins on the map. If two or more
            facts agree on one asset, it sets the pin. If not, it writes a question. <b>Read the note, then press what the crew answered.</b></p>
        </div>
        <nav aria-label="Views">
          <button className={tab === "notes" ? "tab on" : "tab"} aria-pressed={tab === "notes"} onClick={() => go("notes")}>Crew notes</button>
          <button className={tab === "release" ? "tab on" : "tab"} aria-pressed={tab === "release"}
            onClick={() => go("release")}>Release check</button>
          <button onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {error && <div className="error" role="alert">{error} <button onClick={() => setAgain((n) => n + 1)}>Try again</button></div>}
      {tab === "release" ? (
        <ReleaseCheck model={start.model} added={saved.added} settings={saved.settings} notes={start.trial_notes}
          onUse={(settings) => edit(() => ({ settings }))}
          onRemove={() => edit(() => ({ added: [] }))}
          onLook={(l) => { history.pushState(null, "", "#test-note"); setLook(l); setTab("notes"); setWriting(false); setOnly(null); window.scrollTo(0, 0); }} />
      ) : (
        <main className="desk">
          <section className="inbox" aria-label="Crew notes">
            <h2>{saved.map ? "Notes on your map" : "Notes from last night"}</h2>
            <ul>{notes.map((n) => {
              const d = decisionOf(n.id);
              return <li key={n.id}><button className={`note ${d?.state ?? ""}${!writing && !look && n.id === shown?.id ? " on" : ""}`}
                aria-pressed={!writing && n.id === shown?.id} onClick={() => select(n.id)}>
                <b>{stateText(d)}</b><span>{n.text}</span></button></li>;
            })}</ul>
            <button className={writing ? "write on" : "write"} onClick={() => { setWriting(true); setLook(null); }}>Write your own note</button>
          </section>
          <section className="where">
            <MapView map={map} sample={!saved.map} decision={writing ? undefined : decision} only={only} meant={look?.test.meant}
              fix={writing ? (spot && { ...spot, accuracy: 1, age: 0 }) : shown?.fix ?? null}
              noteKey={`${shown?.id}`} pick={writing ? (lon, lat) => setSpot({ lon, lat }) : undefined} />
            <p className="legend">
              <span><i className="sw words" />where the words fit</span><span><i className="sw phone-sw" />near the phone</span>
              {!saved.map && <><span><i className="dot culvert" />culvert</span><span><i className="dot bridge" />bridge</span>
                <span><i className="dot pump" />pump station</span><span><i className="dot gate" />gate</span></>}
            </p>
          </section>
          {writing || !shown ? (
            <Composer sample={!saved.map} spot={spot} setSpot={setSpot}
              onNote={(n) => { edit((s) => ({ own: [...s.own, n].slice(-20) })); select(n.id); }}
              onMap={(m) => { edit(() => ({ map: m, own: [], work: {} })); setDecisions({}); setReadings({}); setSpot(null); setWriting(true); }} />
          ) : (
            <Panel note={shown} reading={readingOf(shown)} decision={decision} work={work} setWork={setWork} only={only} setOnly={setOnly}
              look={look} onBack={() => history.back()}
              next={next && (() => select(next.id))}
              add={canAdd && !isAdded ? () => edit((s) => ({ added: [...s.added,
                { id: `you-${s.added.length + 1}`, text: shown.text, fix: shown.fix, meant: decision!.asset! }].slice(-60) })) : undefined}
              added={Boolean(canAdd && isAdded)} />
          )}
          <Records done={done} pins={pins} map={map} total={notes.length} />
        </main>
      )}
      <footer>The valley, the crews, the assets and the picture from the air are invented. Your answers are saved in this
        browser only. Notes go to the server to be read and are not written to disk there.</footer>
    </div>
  );
}

function Records({ done, pins, map, total }: { done: Done[]; pins: Done[]; map: FeatureCollection; total: number }) {
  const [copied, setCopied] = useState("");
  const text = report(done);
  const save = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(records(done, map), null, 1)], { type: "application/geo+json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "crew-note-pins.geojson";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  };
  const copy = () => {
    (navigator.clipboard?.writeText(text) ?? Promise.reject()).then(() => setCopied("Copied."), () => setCopied("Select the text and copy it."));
  };
  return (
    <section className="records">
      <div>
        <h2>Records with a pin: {pins.length} of {total}</h2>
        <div className="scroll"><table>
          <thead><tr><th>Asset</th><th>Problem</th><th>Decided by</th><th>Longitude, latitude</th></tr></thead>
          <tbody>{pins.map((d) => {
            const f = map.features.find((x) => String(x.properties?.id) === d.decision.asset);
            const at = f?.geometry.type === "Point" ? f.geometry.coordinates : [];
            return <tr key={d.note.id}><td><b>{d.decision.asset}</b></td><td>{d.reading.status}</td>
              <td>{records([d], map).features[0].properties?.decided_by}</td><td className="num">{at.slice(0, 2).map((v) => v.toFixed(5)).join(", ")}</td></tr>;
          })}</tbody>
        </table></div>
        <button onClick={save} disabled={!pins.length}>Download records (GeoJSON)</button>
      </div>
      <div>
        <h2>Shift report</h2>
        <pre>{text}</pre>
        <button onClick={() => { setCopied(""); copy(); }}>Copy report</button> <span role="status">{copied}</span>
      </div>
    </section>
  );
}
