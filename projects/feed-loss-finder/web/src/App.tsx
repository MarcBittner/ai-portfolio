import { useEffect, useMemo, useRef, useState } from "react";
import { compare, type Compared } from "./engine";
import { advise, fixes, type Limits } from "./engine/advice";
import type { Report } from "./engine/diagnose";
import { CaptureError } from "./engine/pcap";
import { INCIDENTS } from "./samples";
import { SizeChart, TimeChart } from "./ui/Charts";
import { Evidence, LostPackets } from "./ui/Evidence";
import { Fixes, NumberField } from "./ui/Fixes";
import { Own, OWN_LIMITS, type Pick } from "./ui/Own";
import { go, parseRoute, routeHash, useRoute } from "./ui/route";
import { Sheet } from "./ui/Sheet";
import { progress } from "./ui/progress";

const n = (x: number) => Math.round(x).toLocaleString("en-US");

type Bytes = { near: ArrayBuffer; far: ArrayBuffer };
type OwnRound = { bytes: Bytes; names: [string, string]; result: Compared; feed: number };

const explain = (e: unknown) => (e instanceof CaptureError ? e.message : "This capture could not be read. Is it a pcap or pcapng file?");

async function loadSample(file: string): Promise<Compared> {
  const get = async (side: string) => {
    const r = await fetch(`/samples/${file}-${side}.pcap`);
    if (!r.ok) throw new Error("missing");
    return r.arrayBuffer();
  };
  const [near, far] = await Promise.all([get("camera"), get("post")]);
  return compare(near, far);
}

export default function App() {
  const route = useRoute();
  const incident = INCIDENTS.find((i) => i.id === route.id);
  const [samples, setSamples] = useState<Record<string, Compared>>({});
  const [failed, setFailed] = useState(false);
  const [own, setOwn] = useState<OwnRound[]>([]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [changed, setChanged] = useState<Record<string, Limits>>({});
  const [resets, setResets] = useState(0);
  const top = useRef<HTMLElement>(null);

  const asked = useRef(new Set<string>());
  useEffect(() => {
    if (!incident || failed) return;
    for (const { file } of incident.rounds.slice(0, route.round)) {
      if (asked.current.has(file)) continue;
      asked.current.add(file);
      loadSample(file).then((c) => setSamples((s) => ({ ...s, [file]: c })), () => {
        asked.current.delete(file);
        setFailed(true);
      });
    }
  }, [incident, route.round, failed]);

  const reports: (Report | undefined)[] = incident
    ? incident.rounds.slice(0, route.round).map((x) => samples[x.file]?.report)
    : own.slice(0, route.round).map((x) => x.result.report);
  const report = reports[route.round - 1];
  const limits = changed[route.id] ?? incident?.limits ?? ownLimits(own[0]?.result.report);
  const list = useMemo(() => (report ? fixes(report, limits) : []), [report, limits]);
  const ready = report && list.length;

  const place = `${route.id}/${route.round}`;
  const was = useRef({ place, step: route.step });
  useEffect(() => {
    if (!ready) return;
    const moved = was.current;
    was.current = { place, step: route.step };
    if (moved.place !== place) top.current?.scrollIntoView({ block: "start" });
    else if (route.step && moved.step !== route.step) document.getElementById(route.step)?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [ready, place, route.step]);

  const reset = () => {
    setOwn([]);
    setChanged({});
    setProblem("");
    setFailed(false);
    setResets(resets + 1);
    go({ id: INCIDENTS[0].id, round: 1, step: "" });
    window.scrollTo({ top: 0 });
  };

  const compareOwn = async ({ near, far }: Pick) => {
    setBusy(true);
    setProblem("");
    try {
      const bytes = { near: await near.arrayBuffer(), far: await far.arrayBuffer() };
      await new Promise((done) => setTimeout(done, 30));
      const result = compare(bytes.near, bytes.far);
      setOwn([...own.slice(0, route.round - 1), { bytes, names: [near.name, far.name], result, feed: 0 }]);
    } catch (e) {
      setProblem(explain(e));
    } finally {
      setBusy(false);
    }
  };
  const chooseFeed = (feed: number) => {
    const x = own[route.round - 1];
    try {
      const result = compare(x.bytes.near, x.bytes.far, feed);
      setOwn(own.map((o, k) => (k === route.round - 1 ? { ...x, feed, result } : o)));
      setProblem("");
    } catch (e) {
      setProblem(explain(e));
    }
  };

  // A reload loses the reader's files, so a later round of theirs has nothing to stand on.
  useEffect(() => {
    // Reset clears the files and moves on in one step: only the address knows the new place already.
    const here = parseRoute(window.location.hash);
    if (here.id === "own" && here.round > own.length + 1) go({ id: "own", round: own.length + 1, step: "" });
  }, [route, own.length]);

  const mine = own[route.round - 1];
  return (
    <>
      <header>
        <div>
          <h1>Feed loss finder</h1>
          <p>For field engineers whose video feed is black, frozen or blocky. Compare a packet capture from each end of the link: see which packets were lost, why, and what to change. Start with the blue button.</p>
        </div>
        <button type="button" onClick={reset}>Reset sample data</button>
      </header>
      <nav aria-label="Feeds">
        {INCIDENTS.map((i) => (
          <a key={i.id} href={routeHash({ id: i.id, round: 1, step: "" })} aria-current={route.id === i.id ? "page" : undefined}>{i.name}</a>
        ))}
        <a href="#own/1" aria-current={route.id === "own" ? "page" : undefined}>Your own captures</a>
      </nav>
      <main ref={top}>
        {incident && (
          <p className="ticket"><b>{incident.feed}.</b> Operator: {incident.report} <span>Ping: {incident.ping}.</span></p>
        )}
        {(incident ? incident.rounds.length > 1 : own.length > 0) && (
          <ol className="rounds">
            {(incident ? incident.rounds.slice(0, route.round) : Array.from({ length: Math.max(route.round, own.length) }, (_, k) => ({ label: k ? `After change ${k}` : "As found" }))).map((x, k) => {
              const p = (incident ? reports[k] : own[k]?.result.report)?.picture;
              return (
                <li key={k}>
                  <a href={routeHash({ id: route.id, round: k + 1, step: "" })} aria-current={route.round === k + 1 ? "step" : undefined}>
                    <b>{k + 1}. {x.label}</b><span>{p ? `${n(p.shown)} of ${n(p.frames)} frames shown` : " "}</span>
                  </a>
                </li>
              );
            })}
          </ol>
        )}
        {failed && !ready && (
          <section className="card"><p className="problem" role="alert">The sample captures did not load.</p><button type="button" onClick={() => setFailed(false)}>Load them again</button></section>
        )}
        {!incident && !mine && <Own key={`${route.round}.${resets}`} round={route.round} busy={busy} problem={problem} onCompare={compareOwn} />}
        {incident && !ready && !failed && <section className="card"><p>Reading the two captures…</p></section>}
        {ready && (
          <Round key={`${place}.${mine?.feed ?? 0}.${resets}`} r={report} before={reports[route.round - 2]} limits={limits} setLimits={(l) => setChanged({ ...changed, [route.id]: l })}
            list={list} route={route} hasNext={!incident || route.round < incident.rounds.length}
            files={incident ? incident.rounds[route.round - 1].file : null}
            own={mine && { names: mine.names, feeds: mine.result.feeds, feed: mine.feed, chooseFeed, problem, again: () => setOwn(own.slice(0, route.round - 1)) }} />
        )}
      </main>
      <footer>The analysis runs in your browser. The sites and reports are invented. The sample captures were recorded on 26 December 2026 in a lab network with a real H.264 stream.</footer>
    </>
  );
}

const ownLimits = (r?: Report): Limits => (r?.rttMs ? { ...OWN_LIMITS, rttMs: Math.max(1, Math.round(r.rttMs)), rttGuessed: false } : OWN_LIMITS);

type RoundProps = {
  r: Report; before?: Report; limits: Limits; setLimits: (l: Limits) => void; list: ReturnType<typeof fixes>; route: ReturnType<typeof useRoute>;
  hasNext: boolean; files: string | null; own?: { names: [string, string]; feeds: string[]; feed: number; chooseFeed: (k: number) => void; problem: string; again: () => void };
};

function Round({ r, before, limits, setLimits, list, route, hasNext, files, own }: RoundProps) {
  const advice = advise(r, limits, list);
  const good = r.finding === "clean" || r.finding === "repaired";
  const sizeFirst = r.finding === "size";
  const showFixes = !good && route.step !== "";
  const next = () => go({ id: route.id, round: route.round + 1, step: "" });
  const news = before && progress(before, r);
  return (
    <>
      <section className={`card finding ${good ? "good" : "bad"}`}>
        <div>
          {own && (
            <p className="files">{own.names.join(" and ")}{own.feeds.length > 1 && (
              <> <label>Feed <select value={own.feed} onChange={(e) => own.chooseFeed(Number(e.target.value))}>{own.feeds.map((f, k) => <option key={k} value={k}>{f}</option>)}</select></label></>
            )} <button type="button" onClick={own.again}>Choose other files</button></p>
          )}
          {own?.problem && <p className="problem" role="alert">{own.problem}</p>}
          {news && <p className="news">{news}</p>}
          <h2>{advice.headline}</h2>
          <dl className="todo">
            <div><dt>Change</dt><dd>{advice.change}</dd></div>
            <div><dt>Note</dt><dd>{advice.leave}</dd></div>
          </dl>
          {own && r.finding === "radio" && r.rttMs === null && (
            <div className="ask">
              <p>{limits.rttGuessed ? `These captures do not show the round trip. ${n(limits.rttMs)} ms is assumed. Enter your ping time and the delay the operator accepts:` : "The advice rests on these two:"}</p>
              <div className="fields">
              <NumberField label="Round trip" unit="ms" value={limits.rttMs} min={1} max={5000} onChange={(rttMs) => setLimits({ ...limits, rttMs, rttGuessed: false })} />
              <NumberField label="Longest delay the operator accepts" unit="ms" value={limits.maxDelayMs} min={0} max={20000} step={100} onChange={(maxDelayMs) => setLimits({ ...limits, maxDelayMs })} />
              </div>
            </div>
          )}
          <dl className="stats">
            <div><dt>{r.finding === "before" ? "Reached the first capture" : "Packets sent"}</dt><dd>{n(r.sent)}</dd></div>
            <div><dt>{r.finding === "before" ? "Missing before" : "Lost on the way"}</dt><dd>{n(r.finding === "before" ? r.before : r.lost)}</dd></div>
            <div><dt>Key frames whole</dt><dd>{r.picture ? `${n(r.picture.keysWhole)} of ${n(r.picture.keys)}` : "not readable"}</dd></div>
            <div><dt>Frames shown</dt><dd>{r.picture ? `${n(r.picture.shown)} of ${n(r.picture.frames)}` : "not readable"}</dd></div>
          </dl>
          <div className="steps">
            {!good && <button type="button" className={route.step === "" ? "primary" : ""} onClick={() => go({ ...route, step: "fixes" })}>Test the usual fixes</button>}
            <button type="button" className={route.step === "fixes" || (good && route.step === "") ? "primary" : ""} onClick={() => go({ ...route, step: "sheet" })}>{good ? "Write the hand-over note" : "Write the change sheet"}</button>
            {!good && hasNext && <button type="button" className={route.step === "sheet" ? "primary" : ""} onClick={next}>Load the captures after the change</button>}
          </div>
        </div>
        {sizeFirst ? <SizeChart r={r} /> : <TimeChart r={r} />}
      </section>
      {r.notes.length > 0 && <ul className="notes">{r.notes.map((x) => <li key={x}>{x}</li>)}</ul>}
      {showFixes && <Fixes r={r} list={list} advice={advice} limits={limits} setLimits={setLimits}
        onNext={route.step === "fixes" ? () => go({ ...route, step: "sheet" }) : undefined} />}
      {route.step === "sheet" && <Sheet r={r} limits={limits} list={list} onNext={!good && hasNext ? next : undefined} />}
      <section className="card">
        <h2>{good ? "What was checked" : "How the cause was found"}</h2>
        <div className="two"><Evidence r={r} />{sizeFirst ? <TimeChart r={r} /> : <SizeChart r={r} />}</div>
        <LostPackets r={r} />
        {files && <p className="files">Open the pair in Wireshark: <a href={`/samples/${files}-camera.pcap`} download>camera side</a>, <a href={`/samples/${files}-post.pcap`} download>far side</a>.</p>}
      </section>
    </>
  );
}
