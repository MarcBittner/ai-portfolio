import { useState } from "react";
import type { Trace } from "./types";

/** One packet through every device, with the line that decided at each. */
export function Path({ traces, said = "" }: { traces: Trace[]; said?: string }) {
  const [pick, setPick] = useState(0);
  const t = traces[Math.min(pick, traces.length - 1)];
  if (!t) return null;
  return (
    <div className="path">
      {traces.length > 1 && (
        <div className="chips" role="group" aria-label="Which traffic">
          {traces.map((x, k) => <button key={x.label} className="chip" aria-pressed={k === pick} onClick={() => setPick(k)}>{x.label}</button>)}
        </div>
      )}
      <ol>
        <li className="end"><b>{t.from}</b><code>{t.src}</code><span>{t.group ? `login ${t.group}` : "no login"}</span></li>
        {t.hops.map((h, k) => (
          <li key={k} className={h.permit ? "ok" : "bad"}>
            <b>{h.device}</b>
            <span className="mark">{h.permit ? "permits" : "drops"}</span>
            <code>{h.rule ? h.rule.text.replace(/^access-list /, "") : h.note}</code>
            {h.rule && <span>{h.kind === "Cisco ASA" ? `line ${h.rule.line} of ${h.device}.cfg` : h.kind}{h.rule.broad ? ", an old broad permit" : ""}</span>}
            {h.moved && <span className="moved">{h.moved}</span>}
          </li>
        ))}
        <li className={`end ${t.result === "permit" ? "" : "missed"}`}><b>{t.result === "permit" ? "Arrives" : t.result === "local" ? "Same segment" : "Never arrives"}</b><code>{t.dst}</code><span>{t.port}</span></li>
      </ol>
      {t.why && t.why !== said && <p className="why">{t.why}</p>}
      {t.note && !t.why && <p className="why">{t.note}</p>}
    </div>
  );
}
