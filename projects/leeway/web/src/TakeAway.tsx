import { useState } from "react";
import { label, type MapData, type TypeData, VERDICT } from "./model";
import { useData, Wait } from "./parts";

const FILES = [
  ["report.html", "Report, executive page first"],
  ["rules.yaml", "The rules that may be used or suggested"],
  ["evalset.jsonl", "Every later case that was approved and what the expert did"],
  ["runbook.md", "Owners, stop conditions, re-check"],
  ["rules.lock", "Baseline for the release gate"],
];

type Reply = { action?: string; why?: string; error?: string };

/** name=value pairs, separated by commas or new lines. Anything else is sent as a name, so it is refused. */
const typed = (text: string) =>
  Object.fromEntries(
    text
      .split(/[,\n]/)
      .map((x) => x.trim())
      .filter(Boolean)
      .map((x) => {
        const [k, ...v] = x.split("=");
        return [k.trim(), v.join("=").trim()];
      }),
  );

function Try({ slug, map }: { slug: string; map: MapData }) {
  const kinds = map.types.filter((t) => t.verdict !== "no_data");
  const [type, setType] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [extra, setExtra] = useState("");
  const [reply, setReply] = useState<Reply | null>(null);
  const [busy, setBusy] = useState(false);
  const chosen = type || kinds[0]?.type || "";
  const detail = useData<TypeData>(chosen ? `/api/type/${slug}?type=${encodeURIComponent(chosen)}` : null).data;
  const call = () => {
    const given = { ...Object.fromEntries(Object.entries(answers).filter(([, v]) => v)), ...typed(extra) };
    setBusy(true);
    setReply(null);
    fetch("/mcp/", {
      method: "POST",
      headers: { "content-type": "application/json", accept: "application/json, text/event-stream" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "check_case", arguments: { case_type: chosen, answers: given, dataset: slug } } }),
    })
      .then((r) => r.json())
      .then((j) => setReply(j.result?.structuredContent ?? { error: j.result?.content?.[0]?.text ?? j.error?.message ?? "No answer." }))
      .catch((e: Error) => setReply({ error: e.message }))
      .finally(() => setBusy(false));
  };
  return (
    <>
      <label className="block">
        Kind of case
        <select value={chosen} onChange={(e) => { setType(e.target.value); setAnswers({}); setReply(null); }}>
          {kinds.map((t) => (
            <option key={t.type} value={t.type}>
              {label(t)} ({VERDICT[t.verdict].short})
            </option>
          ))}
        </select>
      </label>
      {detail && !detail.approve_every_case && detail.criteria.length > 0 && (
        <details>
          <summary>Answer the questions for this kind</summary>
          <div className="fields">
            {detail.criteria.map((c) => (
              <label key={c.key}>
                <span>{c.question}</span>
                <select value={answers[c.key] ?? ""} onChange={(e) => setAnswers({ ...answers, [c.key]: e.target.value })}>
                  <option value="">not sent</option>
                  <option value="yes">yes</option>
                  <option value="no">no</option>
                  <option value="unknown">unknown</option>
                </select>
              </label>
            ))}
          </div>
        </details>
      )}
      <label className="block">
        Try to make it deny. Send anything else, as name=value
        <input type="text" value={extra} maxLength={300} placeholder="deny=yes, fraud=yes" onChange={(e) => setExtra(e.target.value)} />
      </label>
      <button className="primary" disabled={!chosen || busy} onClick={call}>
        Call check_case from this page
      </button>
      {reply && (
        <div className="reply" role="status">
          {reply.error ? (
            <p>{reply.error}</p>
          ) : (
            <>
              <p>
                action: <strong>{reply.action}</strong>
              </p>
              <p>why: {reply.why}</p>
            </>
          )}
        </div>
      )}
    </>
  );
}

export default function TakeAway({ slug }: { slug: string }) {
  const { data: map, error } = useData<MapData>(`/api/map/${slug}`);
  return (
    <>
      <section className="hero">
        <h1>What a team takes away</h1>
        <p className="lead">Files for the client, and three tools their agent calls before it acts.</p>
      </section>
      <section className="panel">
        <h2>Files</h2>
        <ul>
          {FILES.map(([f, what]) => (
            <li key={f}>
              <a href={`/api/files/${slug}/${f}`} target="_blank" rel="noreferrer">{f}</a>: {what}
            </li>
          ))}
        </ul>
      </section>
      <section className="panel" data-tour="mcp">
        <h2>Let an agent ask first</h2>
        <p>
          An MCP server at <code>{location.origin}/mcp/</code> offers <code>list_case_types</code>, <code>get_rule</code> and <code>check_case</code>. <code>check_case</code> answers <code>approve</code> or <code>route_to_person</code>. There is no third answer. A missing, unknown or misspelled answer goes to a person.
        </p>
        {map ? <Try key={slug} slug={slug} map={map} /> : <Wait error={error} />}
        <p className="muted">From a client: <code>claude mcp add --transport http leeway {location.origin}/mcp/</code></p>
      </section>
    </>
  );
}
