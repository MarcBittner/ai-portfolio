import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { TextBox } from "./Handover";
import { sectionOf, sections, windowOf } from "./view";

type Props = {
  capture: string; design: string; collector: string; line: number | null; refTo: RefObject<HTMLElement | null>;
  setLine: (n: number | null) => void; setCapture: (t: string) => void; setDesign: (t: string) => void;
};
type Tab = "read" | "edit" | "design" | "collect";

export default function Evidence({ capture, design, collector, line, refTo, setLine, setCapture, setDesign }: Props) {
  const [tab, setTab] = useState<Tab>(capture ? "read" : "edit");
  const [draft, setDraft] = useState(capture);
  const [plan, setPlan] = useState(design);
  const [at, setAt] = useState(0);
  const [note, setNote] = useState("");
  const all = useMemo(() => sections(capture), [capture]);
  const mark = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (line === null) return;
    setTab("read");
    setAt(sectionOf(all, line));
  }, [line, all]);
  useEffect(() => {
    const row = mark.current, box = row?.parentElement;
    if (row && box) box.scrollTop = row.offsetTop - box.clientHeight / 2;
  }, [line, at, tab]);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > 2_000_000) return setNote("The file is over 2 MB. Send one node at a time.");
    const text = await file.text();
    setDraft(text);
    setNote(`${file.name} is loaded. Press Check this capture.`);
  };

  const s = all[Math.min(at, all.length - 1)];
  const w = s && windowOf(s, line !== null && sectionOf(all, line) === at ? line : null);
  const tabs: [Tab, string][] = [["read", "Capture"], ["edit", "Edit or paste"], ["design", "Design"], ["collect", "Collector script"]];

  return (
    <section ref={refTo}>
      <h2>4. The evidence, yours to change</h2>
      <div className="tabs small" role="group">{tabs.map(([k, name]) => (
        <button key={k} aria-pressed={tab === k} onClick={() => setTab(k)}>{name}</button>))}</div>

      {tab === "read" && (s ? <>
        <label className="field">Command
          <select value={at} onChange={(e) => { setLine(null); setAt(Number(e.target.value)); }}>
            {all.map((x, i) => <option key={x.start} value={i}>{x.head.slice(0, 90)}</option>)}</select></label>
        <div className="code" tabIndex={0}>{w!.lines.map((text, i) => {
          const n = s.start + w!.from + i;
          return <div key={n} ref={n === line ? mark : undefined} className={n === line ? "hit" : ""}><i>{n}</i>{text.replace(/\t/g, "    ")}</div>;
        })}</div>
        {s.lines.length > w!.lines.length && <p>Showing {w!.lines.length} of {s.lines.length} lines.</p>}
      </> : <p>There is no capture here yet. Open Edit or paste.</p>)}

      {tab === "edit" && <>
        <p>Paste a whole capture, or change a line and see what the advice does. Each part starts with a line like <code>##&gt; lspci -vvv</code>.</p>
        <textarea aria-label="Capture text" value={draft} spellCheck={false} onChange={(e) => setDraft(e.target.value)} />
        <div className="row"><button className="main" disabled={!draft.trim()} onClick={() => { setCapture(draft); setNote("Checked. The answer is at the top."); scrollTo({ top: 0, behavior: "smooth" }); }}>Check this capture</button>
          <label className="file">Upload a capture<input type="file" accept=".txt,.log,text/plain" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
          <span role="status">{note}</span></div>
      </>}

      {tab === "design" && <>
        <p>What was promised, how GPUs and NICs are paired, three limits from your own lab, and the versions each partner signs for.</p>
        <textarea aria-label="Design text" value={plan} spellCheck={false} onChange={(e) => setPlan(e.target.value)} />
        <div className="row"><button className="main" disabled={!plan.trim()} onClick={() => { setDesign(plan); setNote("Checked. The answer is at the top."); scrollTo({ top: 0, behavior: "smooth" }); }}>Check this design</button>
          <span role="status">{note}</span></div>
      </>}

      {tab === "collect" && <>
        <p>Run it as root on the node. It changes no setting. With <code>BENCH_DIR</code> set it runs a 60 second read test on all GPUs.</p>
        <TextBox text={collector} file="collect.sh" />
      </>}
    </section>
  );
}
