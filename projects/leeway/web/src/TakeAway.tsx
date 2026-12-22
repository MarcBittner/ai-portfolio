import { useState } from "react";

const FILES = [
  ["report.html", "Report, executive page first"],
  ["rules.yaml", "The rules that passed or may suggest"],
  ["evalset.jsonl", "Every later case a rule approved and what the expert did"],
  ["runbook.md", "Owners, stop conditions, re-check"],
  ["rules.lock", "Baseline for the release gate"],
];

const CALL = { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "check_case", arguments: { case_type: "Pain Management / Viscosupp Injection", answers: {}, dataset: "dmhc" } } };

export default function TakeAway({ slug }: { slug: string }) {
  const [reply, setReply] = useState("");
  const [type, setType] = useState("Pain Management / Viscosupp Injection");
  const call = () => {
    const body = { ...CALL, params: { ...CALL.params, arguments: { ...CALL.params.arguments, case_type: type } } };
    setReply("Calling.");
    fetch("/mcp/", { method: "POST", headers: { "content-type": "application/json", accept: "application/json, text/event-stream" }, body: JSON.stringify(body) })
      .then((r) => r.json())
      .then((j) => setReply(JSON.stringify(j.result?.structuredContent ?? j.result?.content ?? j.error, null, 1)))
      .catch((e: Error) => setReply(e.message));
  };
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
          An MCP server at <code>{location.origin}/mcp/</code> offers <code>list_case_types</code>, <code>get_rule</code> and <code>check_case</code>. <code>check_case</code> answers <code>approve</code> or <code>route_to_person</code>. There is no third answer.
        </p>
        <label className="block">
          Kind of case
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option>Pain Management / Viscosupp Injection</option>
            <option>Pharmacy / Weight Control</option>
            <option>Mental Health / RTC</option>
          </select>
        </label>
        <button className="primary" onClick={call}>Call check_case from this page</button>
        {reply && <pre role="status">{reply}</pre>}
        <p className="muted">From a client: <code>claude mcp add --transport http leeway {location.origin}/mcp/</code></p>
      </section>
    </>
  );
}
