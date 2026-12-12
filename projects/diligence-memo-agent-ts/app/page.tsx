import Workbench from "./workbench";

export default function Page() {
  return (
    <>
      <header className="top">
        <h1>Deal-room precision search</h1>
        <p>
          Ask a private-capital document bundle for a term and get the exact page and words behind it, or a plain
          &quot;not found&quot; that goes to an expert. Hybrid BM25 and embedding retrieval, per-fund isolation and a
          tamper-evident audit log. Synthetic bundle, TypeScript end to end.
        </p>
      </header>
      <Workbench />
    </>
  );
}
