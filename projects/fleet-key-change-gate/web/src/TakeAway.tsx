import { useEffect, useState } from "react";
import type { Fleet } from "./types";

const files = [
  { name: "step-1-add.tf", text: "First apply: the new key next to the old one" },
  { name: "step-2-remove.tf", text: "Second apply: the old key goes" },
  { name: "keygate-ci.yml", text: "The CI step in front of apply" },
  { name: "alerts.yml", text: "The recording rules and the four alert rules" },
  { name: "gateway.yaml", text: "Kubernetes: gateway, disruption budget, network policy" },
  { name: "mesh.yaml", text: "Service mesh: strict mutual TLS and one authorization policy" },
  { name: "mesh-note.md", text: "How a certificate change in the mesh differs from a sensor key change" },
];

export function TakeAway({ fleet }: { fleet: Fleet | null }) {
  const [name, setName] = useState(files[0].name);
  const [body, setBody] = useState("");
  useEffect(() => {
    let old = false;
    fetch(`/files/${name}`).then((r) => r.text()).then((t) => old || setBody(t)).catch(() => old || setBody("The file could not be loaded."));
    return () => {
      old = true;
    };
  }, [name]);
  return (
    <section id="take">
      <h2>Take it with you</h2>
      <div className="two even">
        <div>
          <h3>Files</h3>
          <ul className="plain files">{files.map((f) => <li key={f.name}><button className="link" aria-pressed={f.name === name} onClick={() => setName(f.name)}>{f.name}</button> <span className="muted">{f.text}</span></li>)}</ul>
          <h3>In CI, before apply</h3>
          <pre>{"terraform show -json tfplan > plan.json\nkeygate plan.json fleet.csv"}</pre>
          <p>It ends with 0 when no login is cut off, 2 when sensors are cut off, 3 when nobody is known to use the login and a person has to confirm, and 1 when a file cannot be read. The CSV needs one line per sensor with the login it uses and when it was last used.</p>
          <h3>Change record</h3>
          {fleet?.has_record
            ? <p id="record"><a href="/record" target="_blank" rel="noreferrer">Open the change record</a> · <a href="/api/record.json" download="change-record.json">JSON</a></p>
            : <p className="muted">There is a record once the old keys were removed in the safe order. It holds the proof for each key.</p>}
          <p className="muted small">Such a record can support the controls IA-5, SC-12 and CM-3 of NIST SP 800-53. It is not an assessment.</p>
        </div>
        <div>
          <div className="row"><h3 className="grow">{name}</h3><a href={`/files/${name}`} download={name}>Download</a></div>
          <pre className="tall" tabIndex={0}>{body}</pre>
        </div>
      </div>
    </section>
  );
}

export function StandIns({ fleet }: { fleet: Fleet | null }) {
  return (
    <section id="limits">
      <h2>What is real here, and what is a stand-in</h2>
      <ul>
        <li><b>Real:</b> separate processes for gateway, fleet, control and Prometheus. Signed batches over HTTPS. Every 401 is an answer of the gateway, and every alert was evaluated by Prometheus. Nothing is scripted by time.</li>
        <li><b>Stand-in:</b> the sensors are small programs, not appliances. The customers and all records are invented. The records use the style of the open source Zeek monitor.</li>
        <li><b>No AWS account is used.</b> The gateway keeps the keys itself. It allows at most two active keys per sensor, the same limit <a href="https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html" target="_blank" rel="noreferrer">AWS sets for the access keys of a user</a>.</li>
        <li><b>Shortened:</b> most sensors check in every 6 to 12 seconds, so that a run takes minutes. In the field that is minutes or hours, and last use from AWS comes with a delay. The wait before a removal must be longer there.</li>
        <li><b>Left out:</b> a real cluster, and Grafana, because of its memory.</li>
        {fleet?.fips_version && <li><b>Cryptography:</b> <code>crypto/fips140</code> in the gateway reports enabled = {String(fleet.fips_enabled)}, module version {fleet.fips_version}. Which modules are validated is in the <a href="https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search" target="_blank" rel="noreferrer">public list</a>.</li>}
        {fleet && <li><b>This fleet</b> started at {fleet.fleet_since.slice(0, 16).replace("T", " ")} UTC ({fleet.fleet_why}), with new keys and an empty ledger. Nothing is kept over a restart.</li>}
      </ul>
    </section>
  );
}
