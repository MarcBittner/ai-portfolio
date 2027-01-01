import { useRef, useState } from "react";
import { checkFiles, evidencePath } from "./api";
import { CallView, Tag } from "./CallView";
import type { Call, Kind } from "./types";

const FIELDS: { kind: Kind; label: string; hint: string }[] = [
  { kind: "outside", label: "Capture from outside the firewall", hint: ".pcap or .pcapng, up to 8 MB" },
  { kind: "sbc", label: "Capture from the SBC", hint: ".pcap or .pcapng, up to 8 MB" },
  { kind: "firewall", label: "Firewall log", hint: "lines with a time, action=, src= and dst=" },
  { kind: "contacts", label: "Amazon Connect contact records", hint: "JSON" },
  { kind: "flow", label: "Contact flow log", hint: "JSON lines from CloudWatch" },
];

export function OwnCapture() {
  const [files, setFiles] = useState<Partial<Record<Kind, File>>>({});
  const [ours, setOurs] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [found, setFound] = useState<{ notes: string[]; calls: Call[] } | null>(null);
  const [shown, setShown] = useState(0);
  const round = useRef(0);

  const choose = (kind: Kind, file?: File) => {
    round.current += 1;
    setBusy("");
    setFiles((old) => ({ ...old, [kind]: file }));
    setFound(null);
    setError("");
  };
  const sample = async () => {
    const mine = ++round.current;
    setBusy("sample");
    setError("");
    setFound(null);
    try {
      const loaded = await Promise.all(FIELDS.map(async ({ kind }) => {
        const answer = await fetch(evidencePath("silent", kind));
        if (!answer.ok) throw new Error();
        return [kind, new File([await answer.blob()], `sample-${kind}`)] as const;
      }));
      if (mine !== round.current) return;
      setFiles(Object.fromEntries(loaded));
      setOurs("");
    } catch {
      if (mine === round.current) setError("The sample files could not be loaded. Try again.");
    }
    if (mine === round.current) setBusy("");
  };
  const check = async () => {
    const mine = ++round.current;
    setBusy("check");
    setError("");
    setFound(null);
    try {
      const form = new FormData();
      for (const { kind } of FIELDS) {
        const file = files[kind];
        if (!file) continue;
        if (kind === "outside" || kind === "sbc") {
          if (file.size > 8_000_000) throw new Error(`${file.name} is larger than 8 MB. Save only the calls you need.`);
          form.append(kind, file);
        } else {
          if (file.size > 1_000_000) throw new Error(`${file.name} is larger than 1 MB. Cut it to the time of the calls.`);
          form.append(kind, await file.text());
        }
      }
      form.append("ours", ours);
      const answer = await checkFiles(form);
      if (mine !== round.current) return;
      setFound(answer);
      setShown(0);
    } catch (e) {
      if (mine === round.current) setError(e instanceof Error ? e.message : "These files could not be read.");
    }
    if (mine === round.current) setBusy("");
  };

  return (
    <main className="own">
      <section>
        <h2>Check your own capture</h2>
        <p>One capture is enough to start. With both sides of the firewall the desk can tell your side from the carrier's.
          It reads SIP over UDP and RTP audio headers. Encrypted SIP and SIP over TCP cannot be read.</p>
        <p className="quiet">The files are read in memory for this one check and are not stored. This is a public demo: do not load real calls or patient data.</p>
        <form onSubmit={(e) => { e.preventDefault(); void check(); }}>
          <div className="fields">
            {FIELDS.map(({ kind, label, hint }) => (
              <label key={kind} className="file">
                <b>{label}</b>
                <input type="file" className={files[kind] ? "used" : ""} key={files[kind]?.name ?? "none"} onChange={(e) => choose(kind, e.target.files?.[0])} />
                <small>{files[kind] ? `In use: ${files[kind]!.name}, ${Math.ceil(files[kind]!.size / 1000)} kB` : hint}</small>
              </label>
            ))}
            <label className="file"><b>Address of your SBC (optional)</b>
              <input type="text" value={ours} maxLength={400} placeholder="10.20.0.5" onChange={(e) => setOurs(e.target.value)} />
              <small>Only needed when the desk takes the wrong end for yours</small></label>
          </div>
          <p className="buttons">
            <button type="button" onClick={() => void sample()} disabled={!!busy}>{busy === "sample" ? "Loading…" : "Use sample files"}</button>
            <button className="main" type="submit" disabled={!!busy || (!files.outside && !files.sbc)}>{busy === "check" ? "Reading…" : "Check these files"}</button>
            {!files.outside && !files.sbc && <span className="quiet">Choose a capture or take the sample files.</span>}
          </p>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      {found && (
        <>
          {found.notes.map((n) => <p key={n} className="quiet">{n}</p>)}
          <h2>{found.calls.length === 1 ? "One call found" : `${found.calls.length} calls found`}</h2>
          {found.calls.length > 1 && (
            <div className="picks">{found.calls.map((c, n) => (
              <button type="button" key={c.call_id} aria-pressed={n === shown} onClick={() => setShown(n)}>
                {c.started.slice(11, 19)} {c.verdict.title} <Tag owner={c.verdict.owner} status={c.verdict.status} name={c.verdict.owner_name} />
              </button>))}</div>
          )}
          <CallView call={found.calls[shown]} />
        </>
      )}
    </main>
  );
}
