import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { PipeViewer, type Frame } from "./PipeViewer";
import { RiskMap } from "./RiskMap";
import { DEFECT_TYPES, type Brief, type ClassScore, type DefectType, type Finding, type Point, type SegmentView } from "../src/types";
import type { Run } from "../src/workflow";

type Listing = { segments: SegmentView[]; matched: string[]; sql: string; params: unknown[]; creek: Point[]; school: Point };
type Detail = { segment: SegmentView; findings: Finding[] };

const name = (t: string) => t.replace("_", " ");

function App() {
  const [filter, setFilter] = useState({ minGrade: "", type: "", near: "" });
  const [listing, setListing] = useState<Listing>();
  const [selected, setSelected] = useState("");
  const [detail, setDetail] = useState<Detail>();
  const [frame, setFrame] = useState<Frame>();
  const [active, setActive] = useState("");
  const [brief, setBrief] = useState<Brief>();
  const [blocked, setBlocked] = useState("");
  const [busy, setBusy] = useState(false);
  const [run, setRun] = useState<Run>();
  const [scores, setScores] = useState<ClassScore[]>();
  const [error, setError] = useState("");
  const current = useRef("");
  current.current = selected;

  const loadList = useCallback(async () => {
    const q = new URLSearchParams(Object.entries(filter).filter(([, v]) => v));
    if (filter.near) q.set("radiusM", "100");
    const data = await api<Listing>(`/api/segments?${q}`);
    setListing(data);
    const worst = data.segments.filter((s) => data.matched.includes(s.id)).sort((a, b) => b.risk.score - a.risk.score || b.unreviewed - a.unreviewed)[0];
    if (worst && !data.matched.includes(current.current)) setSelected(worst.id);
  }, [filter]);

  const loadDetail = useCallback(async (id: string) => {
    const d = await api<Detail>(`/api/segments/${id}`);
    if (current.current === id) setDetail(d);
  }, []);

  const fail = (e: unknown) => setError((e as Error).message);

  useEffect(() => { loadList().catch(fail); }, [loadList]);

  useEffect(() => {
    if (!selected) return;
    setBrief(undefined);
    setBlocked("");
    setRun(undefined);
    setActive("");
    loadDetail(selected).catch(fail);
    api<Frame>(`/api/segments/${selected}/frame`).then((f) => current.current === selected && setFrame(f)).catch(fail);
  }, [selected, loadDetail]);

  const refresh = async () => {
    await Promise.all([loadList(), loadDetail(selected)]);
    if (run) setRun(await api<Run>(`/api/runs/${run.id}`));
  };

  const review = async (f: Finding, action: string, type?: DefectType) => {
    setBrief(undefined);
    setBlocked("");
    await api(`/api/findings/${f.id}/review`, { action, type });
    await refresh();
  };

  const confirmAll = async () => {
    for (const f of detail?.findings.filter((x) => x.status === "unreviewed") ?? []) await api(`/api/findings/${f.id}/review`, { action: "confirm" });
    setBlocked("");
    await refresh();
  };

  const workOrder = async () => {
    setBusy(true);
    setBlocked("");
    setBrief(undefined);
    try {
      setBrief(await api<Brief>(`/api/segments/${selected}/work-order`, {}));
    } catch (e) {
      setBlocked((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const reset = async () => {
    await api("/api/reset", {});
    setRun(undefined);
    setBrief(undefined);
    setBlocked("");
    await Promise.all([loadList(), loadDetail(selected)]);
  };

  const seg = detail?.segment;
  const pick = (key: keyof typeof filter) => (e: { target: { value: string } }) => setFilter({ ...filter, [key]: e.target.value });

  return (
    <>
      <header>
        <h1>Pipe inspection review</h1>
        <p>A detector reads sewer inspection footage and marks defects. A person confirms or corrects each label. Only then does the pipe get a work order.</p>
        <p className="mute">Fictional town, synthetic footage, no sign-in. <a href="/docs">API docs (OpenAPI)</a> · <button onClick={() => reset().catch(fail)}>Reset the demo</button></p>
        {error && <p className="note warn">{error}</p>}
      </header>
      <main>
        <section>
          <h2>1. Which pipes need attention?</h2>
          <div className="row">
            <select aria-label="Minimum severity" value={filter.minGrade} onChange={pick("minGrade")}>
              <option value="">Any severity</option>
              {[3, 4, 5].map((g) => <option key={g} value={g}>Grade {g} or worse</option>)}
            </select>
            <select aria-label="Defect type" value={filter.type} onChange={pick("type")}>
              <option value="">Any defect</option>
              {DEFECT_TYPES.map((t) => <option key={t} value={t}>{name(t)}</option>)}
            </select>
            <select aria-label="Near" value={filter.near} onChange={pick("near")}>
              <option value="">Anywhere</option>
              <option value="creek">Within 100 m of the creek</option>
              <option value="school">Within 100 m of the school</option>
            </select>
          </div>
          {listing && <RiskMap segments={listing.segments} matched={listing.matched} creek={listing.creek} school={listing.school} selected={selected} onSelect={setSelected} />}
          <p className="mute">{listing?.matched.length ?? 0} pipes match. Red is high risk, amber medium, green low. Click a pipe.</p>
          <details>
            <summary>The PostGIS query this filter stands for</summary>
            <pre>{listing?.sql}{listing?.params.length ? `\n-- params: ${JSON.stringify(listing.params)}` : ""}</pre>
          </details>
        </section>

        <section>
          <h2>2. Review the AI labels {seg && <>on {seg.id}, {seg.street}</>}</h2>
          {seg && <p><span className={`tag ${seg.risk.band}`}>risk {seg.risk.score} · {seg.risk.band}</span> <span className="mute">{seg.diameterMm} mm {seg.material}, laid {seg.laid}. {seg.risk.reasons.join("; ")}.</span></p>}
          {frame && detail && <PipeViewer frame={frame} findings={detail.findings} lengthM={detail.segment.lengthM} active={active} />}
          <div className="scroll">
            <table>
              <thead><tr><th>AI label</th><th>At</th><th>Grade</th><th>Confidence</th><th>Reviewer</th></tr></thead>
              <tbody>
                {detail?.findings.map((f) => (
                  <tr key={f.id} className={active === f.id ? "sel" : ""} onClick={() => setActive(f.id)}>
                    <td>{name(f.aiType)}</td>
                    <td>{f.atM} m</td>
                    <td>{f.grade}</td>
                    <td>{Math.round(f.confidence * 100)}%</td>
                    <td>
                      {f.status === "unreviewed" ? (
                        <>
                          <button className="primary" onClick={() => review(f, "confirm").catch(fail)}>Confirm</button>{" "}
                          <button onClick={() => review(f, "reject").catch(fail)}>Not a defect</button>{" "}
                          <select aria-label="Relabel" value="" onChange={(e) => review(f, "relabel", e.target.value as DefectType).catch(fail)}>
                            <option value="" disabled>It is…</option>
                            {DEFECT_TYPES.filter((t) => t !== f.aiType).map((t) => <option key={t} value={t}>{name(t)}</option>)}
                          </select>
                        </>
                      ) : <span className="tag">{f.status === "relabelled" ? `relabelled: ${name(f.type)}` : f.status}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {detail && !detail.findings.length && <p className="mute">No defects detected on this pipe.</p>}
          {!!seg?.unreviewed && <div className="row"><button onClick={() => confirmAll().catch(fail)}>Confirm all remaining</button></div>}
        </section>

        <section>
          <h2>3. Draft the work order</h2>
          <p className="mute">A language model writes it from the reviewed findings. Code rejects the draft if it adds a number or a defect nobody confirmed.</p>
          <div className="row"><button className="primary" disabled={busy || !selected} onClick={workOrder}>{busy ? "Writing…" : "Draft work order"}</button></div>
          {blocked && <p className="note warn">{blocked}</p>}
          {brief && (
            <div className="note">
              <p>{brief.text}</p>
              <p className="mute">{brief.writtenBy === "model" ? `Written by a model (${brief.model}) and checked against the findings.` : `Written by a fixed template. ${brief.rejected ?? ""}`}</p>
            </div>
          )}
        </section>

        <section>
          <h2>4. The processing run</h2>
          <p className="mute">Ordered steps with retries, then a wait that only a human review releases. Shaped like a Temporal workflow, run in process.</p>
          <div className="row">
            <button disabled={!selected} onClick={() => api<Run>("/api/runs", { segmentId: selected, failures: 0 }).then(setRun).catch(fail)}>Run this pipe</button>
            <button disabled={!selected} onClick={() => api<Run>("/api/runs", { segmentId: selected, failures: 2 }).then(setRun).catch(fail)}>Run with the detector failing twice</button>
          </div>
          {run && (
            <>
              <p>{run.id}: <span className="tag">{run.status.replace(/_/g, " ")}</span></p>
              <div className="scroll"><table><tbody>
                {run.events.map((e, i) => <tr key={i}><td>{e.activity}</td><td>try {e.attempt}</td><td><span className={`tag ${e.result === "ok" ? "low" : e.result === "failed" ? "high" : "medium"}`}>{e.result}</span></td><td className="mute">{e.detail}</td></tr>)}
              </tbody></table></div>
            </>
          )}
        </section>

        <section className="wide">
          <h2>5. How good is the detector?</h2>
          <div className="row"><button onClick={() => api<{ classes: ClassScore[] }>("/api/eval").then((r) => setScores(r.classes)).catch(fail)}>Score it on 200 labelled frames</button></div>
          {scores && (
            <div className="scroll"><table>
              <thead><tr><th>Defect</th><th>Labelled</th><th>Detected</th><th>Correct</th><th>Precision</th><th>Recall</th></tr></thead>
              <tbody>{scores.map((s) => <tr key={s.type}><td>{name(s.type)}</td><td>{s.labelled}</td><td>{s.found}</td><td>{s.correct}</td><td>{s.precision}%</td><td>{s.recall}%</td></tr>)}</tbody>
            </table></div>
          )}
          <p className="mute">The detector is classic image processing on synthetic frames, with look-alike shadows and glare mixed in so it makes mistakes. That is why a person reviews every label.</p>
        </section>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
