import type { Finding } from "./types";
import { pieces } from "./view";

export function Marked({ text, findings }: { text: string; findings: Finding[] }) {
  return <>{pieces(text, findings).map((p, i) => p.finding
    ? <mark key={i} className={p.finding.level} title={p.finding.why}>{p.text}</mark>
    : <span key={i}>{p.text}</span>)}</>;
}

export function Why({ findings }: { findings: Finding[] }) {
  if (!findings.length) return null;
  return <ul className="why">{findings.map((f, i) =>
    <li key={i}><b className={f.level}>{f.text}</b> {f.why}</li>)}</ul>;
}
