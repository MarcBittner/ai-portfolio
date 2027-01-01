import { useState } from "react";
import { briefText } from "./engine/brief";
import type { Report } from "./engine/check";
import type { Model } from "./engine/graph";
import type { World } from "./engine/parse";
import type { MoreHours, Plan } from "./engine/plan";

export function BriefView({ world, model, plan, more, report }: { world: World; model: Model; plan: Plan; more: MoreHours[]; report: Report | null }) {
  const text = briefText(world, model, plan, more, report);
  const [said, say] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); say("Copied."); } catch { say("The browser did not allow copying. Press Save as text."); }
  };
  const save = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `security-brief-${plan.monday}.txt` });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    say("Saved.");
  };
  const [title, ...lines] = text.trim().split("\n");
  const parts: { head: string; lines: string[] }[] = [];
  for (const [i, l] of lines.entries()) if (l) { if (!lines[i - 1]) parts.push({ head: l, lines: [] }); else parts.at(-1)!.lines.push(l); }
  return (
    <>
      <div className="actions"><button className="main" onClick={copy}>Copy the brief</button><button onClick={save}>Save as text</button><span role="status">{said}</span></div>
      <article className="paper">
        <h2>{title}</h2>
        {parts.map((p) => <section key={p.head}><h3>{p.head}</h3>{p.lines.every((l) => l.startsWith("- ")) ? <ul>{p.lines.map((l) => <li key={l}>{l.slice(2)}</li>)}</ul> : <p>{p.lines.join(" ")}</p>}</section>)}
      </article>
      {!report && <p className="small">When the week is over, <a href="#check">check the work</a>. The result is then added here.</p>}
    </>
  );
}
