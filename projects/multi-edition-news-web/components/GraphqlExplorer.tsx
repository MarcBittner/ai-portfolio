"use client";

import { useState } from "react";

const SAMPLE = `{
  frontPage(edition: "emea", first: 2) {
    headline
    canonical
    corrections { note }
  }
}`;

export default function GraphqlExplorer() {
  const [query, setQuery] = useState(SAMPLE);
  const [result, setResult] = useState("");

  async function run() {
    setResult("Running…");
    const res = await fetch("/api/graphql", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ query }),
    });
    setResult(JSON.stringify(await res.json(), null, 2));
  }

  return (
    <section className="panel" aria-labelledby="gql">
      <h2 id="gql">Partner API: GraphQL</h2>
      <label htmlFor="query">Query</label>
      <textarea id="query" rows={8} value={query} onChange={(e) => setQuery(e.target.value)} />
      <button type="button" onClick={run}>
        Run query
      </button>
      {result && (
        <pre tabIndex={0} data-testid="gql-result">
          {result}
        </pre>
      )}
    </section>
  );
}
