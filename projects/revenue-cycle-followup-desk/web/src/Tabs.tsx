import { useEffect, useState } from "react";
import { AuditRow, Overview, get, getText, money, post, when } from "./api";

type Run = (work: () => Promise<unknown>) => Promise<void>;

export function Feeds({ data, run }: { data: Overview; run: Run }) {
  return (
    <section>
      <h2>Receive the next delivery</h2>
      <p>The data platform team owns the pipelines. This application checks each delivery against a written contract and loads it whole or not at all.</p>
      <div className="row">
        {Object.entries(data.scenarios).map(([key, label]) => (
          <button key={key} onClick={() => run(() => post("deliveries", { scenario: key }))}>
            {label}
          </button>
        ))}
      </div>
      <h2>Deliveries</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Batch</th>
              <th>Feed</th>
              <th>Data as of</th>
              <th className="num">Rows</th>
              <th>Result</th>
            </tr>
          </thead>
          <tbody>
            {data.batches.map((b) => (
              <tr key={b.id}>
                <td>{b.id}</td>
                <td>{b.feed}</td>
                <td>{when(b.asOf)}</td>
                <td className="num">{b.rowCount}</td>
                <td className={b.accepted ? "" : "urgent"}>{b.accepted ? "Loaded" : `Refused. ${b.problems.join(" ")}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>Data contracts</h2>
      {data.feeds.map((f) => (
        <p key={f.feed}>
          <b>{f.feed}</b>: refreshed at least every {f.refreshHours} hours; row count and the sum of <code>{f.totalColumn}</code> must match what the platform declares.
          Columns:{" "}
          {Object.entries(f.columns).map(([name, kind]) => (
            <code key={name} title={kind}>
              {name}
            </code>
          ))}
        </p>
      ))}
    </section>
  );
}

export function Certified({ data, run }: { data: Overview; run: Run }) {
  const download = (id: number) =>
    run(async () => {
      const url = URL.createObjectURL(new Blob([await getText(`certifications/${id}/csv`)], { type: "text/csv" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = `revenue-cycle-snapshot-${id}.csv`;
      link.click();
      URL.revokeObjectURL(url);
    });
  return (
    <section>
      <h2>Before a snapshot can be certified</h2>
      <ul className="checks">
        {data.checks.map((c) => (
          <li key={c.name} className={c.ok ? "good" : "bad"}>
            <b>{c.ok ? "Pass" : "Fail"}</b> {c.name}
            {c.detail && <small>{c.detail}</small>}
          </li>
        ))}
      </ul>
      <button disabled={!!data.certifyBlocked} onClick={() => run(() => post("certifications", {}))}>
        Certify snapshot
      </button>
      {data.certifyBlocked && <p className="muted">Only the lead can certify. Change "Signed in as" to J. Chen.</p>}
      <h2>Certified snapshots</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>No.</th>
              <th>Certified</th>
              <th className="num">Claims</th>
              <th className="num">Open balance</th>
              <th>Fingerprint (SHA-256)</th>
              <th>File</th>
            </tr>
          </thead>
          <tbody>
            {data.certifications.map((c) => (
              <tr key={c.id}>
                <td>{c.id}</td>
                <td>
                  {c.certifiedBy}
                  <small>{when(c.createdAt)}</small>
                </td>
                <td className="num">{c.claimCount}</td>
                <td className="num">{money(c.openCents)}</td>
                <td>
                  <code>{c.sha256.slice(0, 16)}</code>
                  <small>{c.intact ? "Matches the stored rows" : "Does NOT match the stored rows"}</small>
                </td>
                <td>
                  <button className="link" onClick={() => download(c.id)}>
                    Download CSV
                  </button>
                </td>
              </tr>
            ))}
            {!data.certifications.length && (
              <tr>
                <td colSpan={6} className="muted">
                  None yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Audit({ version }: { version: number }) {
  const [rows, setRows] = useState<AuditRow[]>([]);
  const [result, setResult] = useState("");
  useEffect(() => {
    get<AuditRow[]>("audit").then(setRows);
    setResult("");
  }, [version]);
  return (
    <section>
      <h2>Audit history</h2>
      <p>Each row carries a fingerprint of itself and of the row before it, and the database refuses to change or delete one.</p>
      <div className="row">
        <button
          onClick={async () => {
            const v = await get<{ ok: boolean; checked: number; brokenAt: number | null }>("audit/verify");
            setResult(v.ok ? `Chain intact: ${v.checked} rows checked.` : `Chain broken at row ${v.brokenAt}.`);
          }}
        >
          Verify history
        </button>
        <b>{result}</b>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>No.</th>
              <th>When</th>
              <th>Who</th>
              <th>Claim</th>
              <th>What happened</th>
              <th>Fingerprint</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.seq}>
                <td>{r.seq}</td>
                <td>{when(r.at)}</td>
                <td>
                  {r.actor}
                  <small>{r.role}</small>
                </td>
                <td>{r.claimNo}</td>
                <td className="wide">{r.detail}</td>
                <td>
                  <code>{r.hash.slice(0, 10)}</code>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
