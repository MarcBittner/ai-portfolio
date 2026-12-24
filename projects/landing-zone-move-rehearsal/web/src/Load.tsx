import { useState } from "react";
import type { Update } from "./App";
import { type Workspace, addLogs, validateOrg } from "./rehearse";
import { emptyDraft } from "./sample";

const MAX_BYTES = 40_000_000;

async function readFile(file: File): Promise<string> {
  const stream = file.name.endsWith(".gz") ? file.stream().pipeThrough(new DecompressionStream("gzip")) : file.stream();
  const reader = stream.pipeThrough(new TextDecoderStream()).getReader();
  let text = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return text;
    text += value;
    if (text.length > MAX_BYTES) { await reader.cancel(); throw new Error(`${file.name} is larger than 40 MB unpacked. Load a shorter period.`); }
  }
}

function example(w: Workspace): string {
  const account = w.org.nodes.find((n) => n.name === "data-exchange-prod") ?? w.org.nodes.find((n) => n.kind === "account")!;
  return JSON.stringify({ Records: [{
    eventVersion: "1.11", eventTime: new Date().toISOString().replace(/\.\d+Z$/, "Z"), eventSource: "s3.amazonaws.com", eventName: "PutObject", awsRegion: "us-east-2",
    sourceIPAddress: "198.51.100.14", userAgent: "legacy-transfer/2.1", requestParameters: { bucketName: "exchange-inbox", key: "incoming/batch-0412.csv" },
    userIdentity: { type: "IAMUser", accountId: account.id, arn: `arn:aws:iam::${account.id}:user/partner-drop`, userName: "partner-drop" },
    eventCategory: "Data", managementEvent: false, recipientAccountId: account.id, tlsDetails: { tlsVersion: "TLSv1.1", cipherSuite: "ECDHE-RSA-AES128-SHA" },
  }] }, null, 1);
}

export function Load({ w, update, restart }: { w: Workspace; update: Update; restart: (w: Workspace) => void }) {
  const [log, setLog] = useState("");
  const [org, setOrg] = useState(() => JSON.stringify({ ...w.org, moves: w.moves }, null, 1));
  const [note, setNote] = useState<{ bad: boolean; text: string } | null>(null);
  const [orgNote, setOrgNote] = useState("");

  const add = (texts: string[]) => {
    try {
      let next = w;
      const messages = texts.map((t) => { const r = addLogs(next, t); next = r.workspace; return r.message; });
      update(() => next);
      setNote({ bad: false, text: messages.join(" ") });
    } catch (e) { setNote({ bad: true, text: (e as Error).message }); }
  };
  const files = async (chosen: FileList | null) => {
    if (!chosen?.length) return;
    try { add(await Promise.all([...chosen].map(readFile))); } catch (e) { setNote({ bad: true, text: (e as Error).message || "The file could not be read." }); }
  };
  const useOrg = () => {
    try {
      const next = validateOrg(org);
      const asked = (JSON.parse(org) as { moves?: Record<string, string> }).moves ?? {};
      const node = (id: string) => next.nodes.find((n) => n.id === id);
      const moves: Record<string, string> = {};
      for (const [account, to] of Object.entries(asked)) {
        if (node(account)?.kind !== "account" || !node(to) || node(to)!.kind === "account") throw new Error(`The move of ${account} to ${to} names an account or OU that is not in the file.`);
        if (node(account)!.parent !== to) moves[account] = to;
      }
      const ids = new Set(next.nodes.map((n) => n.id));
      restart(emptyDraft(next, w.calls.filter((c) => ids.has(c.account)), w.date, moves));
    } catch (e) { setOrgNote((e as Error).message); }
  };

  return (
    <section id="load" className="panel two">
      <div>
        <h2>CloudTrail log</h2>
        <p className="note">Log files as AWS delivers them (.json or .json.gz), <code>lookup-events</code> output, or one record per line. Read in this tab only.</p>
        <textarea aria-label="CloudTrail records" rows={9} spellCheck={false} value={log} onChange={(e) => setLog(e.target.value)} placeholder='{"Records": [ ... ]}' />
        <div className="inline">
          <button disabled={!log.trim()} onClick={() => add([log])}>Add these records</button>
          <button className="quiet" onClick={() => setLog(example(w))}>Fill in an example record</button>
          <input type="file" aria-label="CloudTrail files" multiple accept=".json,.gz,.jsonl,.txt" onChange={(e) => { void files(e.target.files); e.target.value = ""; }} />
        </div>
        {note && <p role={note.bad ? "alert" : "status"}>{note.text}</p>}
      </div>
      <div>
        <h2>Organization</h2>
        <p className="note">OUs, accounts, policies, planned moves and guardrails in one file. Edit this one or paste your own in the same form. Logs of accounts that stay in the file are kept.</p>
        <textarea aria-label="Organization file" rows={9} spellCheck={false} value={org} onChange={(e) => setOrg(e.target.value)} />
        <div className="inline"><button onClick={useOrg}>Use this organization</button></div>
        {orgNote && <p role="alert">{orgNote}</p>}
      </div>
    </section>
  );
}
