import { useState } from "react";
import type { Update } from "./App";
import { VERDICT } from "./App";
import { type Workspace, addLogs, rehearse, validateOrg } from "./rehearse";
import { emptyDraft } from "./sample";

const MAX_BYTES = 40_000_000;

async function readFile(file: File): Promise<string> {
  const stream = file.name.endsWith(".gz") ? file.stream().pipeThrough(new DecompressionStream("gzip")) : file.stream();
  const reader = stream.pipeThrough(new TextDecoderStream()).getReader();
  let text = "";
  for (;;) {
    const { done, value } = await reader.read().catch(() => { throw new Error(`${file.name} could not be read. Is it a complete .json or .json.gz file?`); });
    if (done) return text;
    text += value;
    if (text.length > MAX_BYTES) { await reader.cancel(); throw new Error(`${file.name} is larger than 40 MB unpacked. Load a shorter period.`); }
  }
}

function example(w: Workspace): string {
  const account = w.org.nodes.find((n) => n.name === "data-exchange-prod") ?? w.org.nodes.find((n) => n.kind === "account")!;
  return JSON.stringify({ Records: [{
    eventVersion: "1.11", eventID: "00000000-0000-4000-9000-000000000001", eventTime: new Date().toISOString().replace(/\.\d+Z$/, "Z"), eventSource: "s3.amazonaws.com", eventName: "PutObject", awsRegion: "us-east-2",
    sourceIPAddress: "198.51.100.14", userAgent: "legacy-transfer/2.1", requestParameters: { bucketName: "exchange-inbox", key: "incoming/batch-0412.csv" },
    userIdentity: { type: "IAMUser", accountId: account.id, arn: `arn:aws:iam::${account.id}:user/partner-drop`, userName: "partner-drop" },
    eventCategory: "Data", managementEvent: false, recipientAccountId: account.id, tlsDetails: { tlsVersion: "TLSv1.1", cipherSuite: "ECDHE-RSA-AES128-SHA" },
  }] }, null, 1);
}

export function Load({ w, update, restart, said, show }: { w: Workspace; update: Update; restart: (w: Workspace, note: string) => void; said: string; show: (account: string) => void }) {
  const [log, setLog] = useState("");
  const [typed, setTyped] = useState<string | null>(null); // until the reader types, the field follows the rehearsal
  const org = typed ?? JSON.stringify({ ...w.org, moves: w.moves }, null, 1);
  const [note, setNote] = useState<{ bad: boolean; text: string; show?: { id: string; name: string } } | null>(null);
  const [orgNote, setOrgNote] = useState({ bad: false, text: said });

  const add = (texts: string[]) => {
    try {
      let next = w;
      const messages = texts.map((t) => { const r = addLogs(next, t); next = r.workspace; return r.message; });
      update(() => next);
      const old = new Map(rehearse(w).accounts.map((a) => [a.account.id, a.verdict]));
      const changed = rehearse(next).accounts.filter((a) => a.verdict !== old.get(a.account.id));
      const effect = changed.length ? changed.map((a) => `${a.account.name} now reads "${VERDICT[a.verdict]}".`).join(" ") : "No verdict changed.";
      setNote({ bad: false, text: `${messages.join(" ")} ${effect}`, show: changed[0] && { id: changed[0].account.id, name: changed[0].account.name } });
    } catch (e) {
      const text = (e as Error).message;
      // A double click must not hide what the first click did.
      setNote((old) => (old?.show && /already loaded/.test(text) ? { ...old, text: old.text.startsWith(text) ? old.text : `${text} ${old.text}` } : { bad: true, text }));
    }
  };
  const files = async (chosen: FileList | null) => {
    if (!chosen?.length) return;
    const list = [...chosen];
    setNote({ bad: false, text: "Reading..." });
    try { add(await Promise.all(list.map(readFile))); } catch (e) { setNote({ bad: true, text: (e as Error).message }); }
  };
  const useOrg = () => {
    try {
      const next = validateOrg(org);
      const asked = (JSON.parse(org) as { moves?: Record<string, string> }).moves ?? {};
      if (typeof asked !== "object" || Array.isArray(asked)) throw new Error("moves must name each account id with its target OU id.");
      const node = (id: string) => next.nodes.find((n) => n.id === id);
      const moves: Record<string, string> = {};
      for (const [account, to] of Object.entries(asked)) {
        if (node(account)?.kind !== "account" || !node(to) || node(to)!.kind === "account") throw new Error(`The move of ${account} to ${to} names an account or OU that is not in the file.`);
        if (node(account)!.parent !== to) moves[account] = to;
      }
      const ids = new Set(next.nodes.map((n) => n.id));
      const calls = w.calls.filter((c) => ids.has(c.account));
      const seen = new Set([...w.seen].filter((x) => ids.has(x.split("|")[0])));
      const accounts = next.nodes.filter((n) => n.kind === "account");
      const silent = accounts.filter((n) => !calls.some((c) => c.account === n.id)).length;
      restart({ ...emptyDraft(next, calls, w.date, moves), seen }, `In use: ${accounts.length} accounts, ${next.policies.length} policies, ${Object.keys(moves).length} planned moves. Accounts without a log: ${silent}. Drafts and answers were cleared.`);
    } catch (e) { setOrgNote({ bad: true, text: (e as Error).message }); }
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
        {note && <p role={note.bad ? "alert" : "status"}>{note.text} {note.show && <button className="link" onClick={() => show(note.show!.id)}>Show {note.show.name}</button>}</p>}
      </div>
      <div>
        <h2>Organization</h2>
        <p className="note">OUs, accounts, policies, planned moves and guardrails in one file. Edit this one or paste your own in the same form. Logs of accounts that stay in the file are kept.</p>
        <textarea aria-label="Organization file" rows={9} spellCheck={false} value={org} onChange={(e) => setTyped(e.target.value)} />
        <div className="inline"><button onClick={useOrg}>Use this organization</button></div>
        {orgNote.text && <p role={orgNote.bad ? "alert" : "status"}>{orgNote.text}</p>}
      </div>
    </section>
  );
}
