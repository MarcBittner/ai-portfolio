import { useRef, useState } from "react";
import type { Brief } from "./types";
import { briefText, WORD } from "./view";

export function BriefPanel({ brief }: { brief: Brief }) {
  const [said, setSaid] = useState("");
  const body = useRef<HTMLDivElement>(null);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(briefText(brief));
      setSaid("Copied.");
    } catch {
      const range = document.createRange();
      range.selectNodeContents(body.current!);
      const s = window.getSelection();
      s?.removeAllRanges();
      s?.addRange(range);
      setSaid("This browser does not allow copying. The text is selected, so copy it by hand.");
    }
  };
  return (
    <section className="panel" id="brief">
      <h2>Brief for the steering committee</h2>
      <p className="by"><span className="tag plain">{brief.by === "model" ? "Model, checked by code" : "Rules, no model"}</span> {brief.note}</p>
      <div ref={body}>
        <p>{brief.opening}</p>
        {brief.promises && <p><b>{brief.promises}</b></p>}
        <ul className="brief">
          {brief.lines.map((x) => (
            <li key={x.id}><span className={`tag ${x.decision}`}>{WORD[x.decision]}</span>
              <div><b>{x.name}.</b> {x.text} <span className="next">Next: {x.next}</span>
                {x.rejected && <small className="wrong">{x.rejected}</small>}</div></li>
          ))}
        </ul>
      </div>
      <div className="row"><button onClick={() => void copy()}>Copy the brief</button><span role="status">{said}</span></div>
    </section>
  );
}
