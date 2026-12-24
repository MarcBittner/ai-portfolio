import { useState } from "react";
import { api } from "./api";

const CALLS: Record<string, object> = {
  "List the tools": { jsonrpc: "2.0", id: 1, method: "tools/list" },
  "Search responses": { jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "search_responses", arguments: { question: "payment failed" } } },
  "Ask the study": { jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "ask_research", arguments: { question: "Why did people distrust the final price?" } } },
  "Get release verdict": { jsonrpc: "2.0", id: 4, method: "tools/call", params: { name: "release_verdict", arguments: {} } },
};

export default function Mcp() {
  const [sent, setSent] = useState<object>();
  const [got, setGot] = useState<unknown>();
  const [error, setError] = useState("");
  const call = (body: object) => {
    setSent(body);
    setGot(undefined);
    setError("");
    api("/mcp", body).then(setGot).catch((e) => setError(e.message));
  };
  return (
    <section>
      <h2>The same feature, for agents</h2>
      <p>
        An assistant can reach the study through the Model Context Protocol at <code>{location.origin}/mcp</code>. The
        tools only read, and answers pass the same guards as the screen.
      </p>
      <div className="row">{Object.entries(CALLS).map(([name, body]) => <button key={name} onClick={() => call(body)}>{name}</button>)}</div>
      {error && <p className="bad">{error}</p>}
      {sent && <><h3>Request</h3><pre>{JSON.stringify(sent, null, 2)}</pre></>}
      {got !== undefined && <><h3>Reply</h3><pre>{JSON.stringify(got, null, 2)}</pre></>}
    </section>
  );
}
