import { useEffect, useRef, useState } from "react";
import { text, type Setup } from "./api";

function save(name: string, content: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type: "text/plain" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function Data({ setup, change }: { setup: Setup; change: (part: Partial<Setup>) => void }) {
  const [csv, setCsv] = useState(setup.csv);
  const [share, setShare] = useState(String(Math.round(setup.share * 100)));
  const [def, setDef] = useState(setup.default);
  const [problem, setProblem] = useState("");
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => { setCsv(setup.csv); setShare(String(Math.round(setup.share * 100))); setDef(setup.default); }, [setup]);

  const fetchText = (kind: "map" | "sitemap" | "crawl", then: (t: string) => void) => {
    setProblem("");
    text(setup, kind).then(then, (e: Error) => setProblem(e.message));
  };
  const setLimit = () => {
    const v = Number(share);
    if (share.trim() === "" || !(v >= 0 && v <= 100)) setShare(String(Math.round(setup.share * 100)));
    else if (v / 100 !== setup.share) change({ share: v / 100 });
  };
  const fresh = { main: [], shipped: [], broken: false };
  return (
    <section>
      <h2>Rules and your own crawl</h2>
      <label className="field"><span>A page counts as translated from</span>
        <span><input type="number" min={0} max={100} value={share} onChange={(e) => setShare(e.target.value)} onBlur={setLimit} onKeyDown={(e) => e.key === "Enter" && setLimit()} /> % of its text</span></label>
      <label className="field"><span>Default language</span>
        <input className="tag" value={def} maxLength={12} onChange={(e) => setDef(e.target.value)} onBlur={() => def !== setup.default && change({ default: def })}
          onKeyDown={(e) => e.key === "Enter" && def !== setup.default && change({ default: def })} /></label>
      <p>Paste a crawl as CSV. It needs <code>url</code>, <code>lang</code> and <code>text</code>. It also reads <code>content_id</code>, <code>canonical</code>, <code>hreflang</code>,
        {" "}<code>robots</code>, <code>blocked</code>, <code>sitemap</code>, <code>status</code>, <code>rendered_text</code>, <code>links</code>, <code>searches</code> and <code>title</code>.</p>
      <textarea rows={6} spellCheck={false} aria-label="Crawl as CSV" value={csv} onChange={(e) => setCsv(e.target.value)} />
      <div className="buttons">
        <button className="main" disabled={!csv.trim()} onClick={() => change({ ...fresh, csv })}>Plan this crawl</button>
        <button className="plain" onClick={() => file.current?.click()}>Open a file</button>
        <button className="plain" onClick={() => fetchText("crawl", setCsv)}>Fill in the sample crawl</button>
        <input ref={file} type="file" accept=".csv,text/csv" hidden onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          if (f.size > 7_500_000) { setProblem("The file is over 7.5 MB. Send one section of the site at a time."); return; }
          setProblem("");
          f.text().then(setCsv, () => setProblem("The file cannot be read."));
        }} />
      </div>
      <h3>Take the plan with you</h3>
      <div className="buttons">
        <button className="plain" onClick={() => fetchText("map", (t) => save("address-map.csv", t))}>Download address map</button>
        <button className="plain" onClick={() => fetchText("sitemap", (t) => save("sitemap.xml", t))}>Download sitemap</button>
      </div>
      <p className="quiet">The map tells a template what each address should say. A release job can hold a new crawl against it with <code>lessonaddress check address-map.csv crawl.csv</code>.</p>
      {problem && <p className="off" role="alert">{problem}</p>}
    </section>
  );
}
