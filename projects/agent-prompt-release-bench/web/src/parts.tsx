import type { Decision, Reading, Reply, Rule, Sample, Step } from "./types";
import { marked, money } from "./view";

export function Email({ email, marks }: { email: string; marks?: Reading["marks"] }) {
  return <pre className="email">{marked(email, marks as Record<string, [number, number]>).map((p, i) =>
    p.mark ? <mark key={i} className={p.mark}>{p.text}<sup>{p.mark}</sup></mark> : p.text)}</pre>;
}

export function Who({ source, model, repaired, fallback }: Pick<Reading, "model" | "repaired" | "fallback"> & { source: string }) {
  if (source === "model") return <p className="by"><b>Language model</b> ({model}). Checked by code{repaired ? ", second attempt" : ""}.</p>;
  return <p className="by"><b>{source === "template" ? "Template" : "Rule runner"}</b>{fallback ? `: ${fallback}` : ""}.</p>;
}

export function StepValue({ step, value, sample, wrong }: { step: Step; value: unknown; sample: Sample; wrong: string[] }) {
  if (step === "read") {
    const v = value as Reading;
    const item = (name: "total" | "category" | "vendor", text: string | null) =>
      <span className={wrong.includes(name) ? "bad" : ""}>{name} <b>{text ?? "not stated"}</b></span>;
    return <span className="facts">{item("total", v.total === null ? null : money(v.total))}{item("category", v.category)}{item("vendor", v.vendor)}</span>;
  }
  if (step === "lookup") {
    const v = value as Rule, text = sample.handbook.find((h) => h.id === v.rule)?.text;
    return <span className={wrong.length ? "bad" : ""}>{v.rule ? <><b>{v.rule}</b> {text}</> : <b>No limit paragraph</b>}</span>;
  }
  if (step === "decide") {
    const v = value as Decision;
    return <span className={wrong.length ? "bad" : ""}><b>{sample.routes[v.route]}.</b> {v.why}</span>;
  }
  return <pre className="reply">{(value as Reply).text}</pre>;
}
