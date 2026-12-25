import { useState } from "react";
import type { Input } from "./plan";

const PARTS = [
  ["current", "Schema today", "GraphQL SDL, as the server runs now."],
  ["proposed", "Proposed schema", "GraphQL SDL of the release."],
  ["operations", "Operations", 'The queries the apps send. Above each: "# apps: name version, name *".'],
  ["apps", "Apps", "One row per version: sessions of the last four Fridays, and whether an update can be forced."],
  ["screens", "Screens", "Share of sessions that send the operation, and what one failure costs."],
  ["features", "Features", "Worth per week, hours for a bridge, and the schema members it changes, separated by spaces."],
] as const;

export function Files({ input, use, close }: { input: Input; use: (i: Input) => void; close: () => void }) {
  const [draft, setDraft] = useState(input), [error, setError] = useState(""), [part, setPart] = useState<(typeof PARTS)[number][0]>("proposed");
  const p = PARTS.find((x) => x[0] === part)!;
  const go = () => { try { use({ ...draft, choices: {}, forced: [] }); } catch (e) { setError(e instanceof Error ? e.message : String(e)); } };
  return <section className="panel"><div className="row"><h2>Your own files</h2><button onClick={close}>Close</button></div>
    <p className="soft small">Edit or paste each part. The files stay in this browser tab: the check runs here, not on a server.</p>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="row tabs" role="group" aria-label="Files">{PARTS.map(([k, name]) => <button key={k} aria-pressed={k === part} onClick={() => setPart(k)}>{name}</button>)}</div>
    <p className="small">{p[2]}</p>
    <textarea aria-label={p[1]} rows={18} spellCheck={false} value={draft[part]} onChange={(e) => setDraft({ ...draft, [part]: e.target.value })} />
    <p><button className="go" onClick={go}>Judge these files</button></p></section>;
}
