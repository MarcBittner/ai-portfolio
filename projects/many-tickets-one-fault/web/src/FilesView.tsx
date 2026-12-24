import { useEffect, useRef, useState } from "react";
import { ApiError } from "./api";
import type { Files, Problem } from "./types";

const COLLECT: [string, string, string][] = [
  ["On each switch, saved as one log per switch", "switch log",
    "terminal length 0\nshow running-config\nshow interfaces status\nshow interfaces status err-disabled\nshow cdp neighbors\nshow mac address-table"],
  ["On the DHCP server", "two exports",
    "Get-DhcpServerv4Scope | Export-Csv dhcp-scopes.csv -NoTypeInformation\n"
    + "Get-DhcpServerv4Scope | Get-DhcpServerv4Lease -AllLeases | Export-Csv dhcp-leases.csv -NoTypeInformation"],
  ["From the helpdesk and the asset list", "three CSV files",
    "ticket,opened,asset,text\nasset,type,user,mac,switch,port,static_ip\ncheck,from,to,protocol,port,expect"],
];

export function FilesView({ files, draft: started, at, onDraft, onUse }: {
  files: Files; draft: Files | null; at: string; onDraft: (f: Files) => void; onUse: (f: Files) => Promise<void>;
}) {
  const draft = started ?? files;
  const setDraft = onDraft;
  const [, wanted, line] = at.match(/^(.+?)(?::(\d+))?$/) ?? [];
  const [name, setName] = useState(wanted && wanted in draft ? wanted : Object.keys(draft)[0] ?? "");
  const [problems, setProblems] = useState<Problem[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const [jump, setJump] = useState(line ? Number(line) : 0);

  useEffect(() => {
    const el = box.current;
    if (!el || !jump) return;
    const lines = el.value.split("\n");
    const start = lines.slice(0, jump - 1).join("\n").length + (jump > 1 ? 1 : 0);
    el.focus({ preventScroll: true });
    el.setSelectionRange(start, start + (lines[jump - 1]?.length ?? 0));
    el.scrollTop = Math.max(0, (el.scrollHeight / lines.length) * (jump - 5));
    setJump(0);
  }, [jump, name]);

  const add = async (list: FileList | null) => {
    const texts = await Promise.all(Array.from(list ?? []).map(async (f) => [f.name, await f.text()] as const));
    if (!texts.length) return;
    setDraft({ ...draft, ...Object.fromEntries(texts) });
    setName(texts[0][0]);
  };
  const paste = () => {
    let n = 1;
    while (`pasted-${n}.txt` in draft) n++;
    setDraft({ ...draft, [`pasted-${n}.txt`]: "" });
    setName(`pasted-${n}.txt`);
  };
  const remove = () => {
    const { [name]: _, ...rest } = draft;
    setDraft(rest);
    setName(Object.keys(rest)[0] ?? "");
  };
  const use = async () => {
    setBusy(true);
    setError("");
    setProblems([]);
    try {
      await onUse(draft);
    } catch (e) {
      setError((e as Error).message);
      setProblems(e instanceof ApiError ? e.problems : []);
      setBusy(false);
    }
  };

  return (
    <>
      <section className="lead">
        <h1>Use your own network</h1>
        <p className="why">Edit the sample, or remove it and add what you collected. Files are recognized by what is in them, not by
          their name. Take passwords and keys out of the logs first. The app does not need them.</p>
      </section>
      <div className="columns files">
        <section>
          <ul className="list">{Object.keys(draft).map((f) => (
            <li key={f}><button aria-pressed={f === name} onClick={() => setName(f)}>{f}
              {problems.some((p) => p.file === f) && <em className="bad">problem</em>}</button></li>))}</ul>
          <p className="actions">
            <label className="pick">Add files<input type="file" multiple onChange={(e) => {
              add(e.target.files);
              e.target.value = "";
            }} /></label>
            <button onClick={paste}>Paste a file</button>
            <button onClick={() => {
              setDraft({});
              setName("");
            }}>Remove all</button>
          </p>
        </section>
        <section>
          {error && <div className="alert" role="alert"><b>{error}</b><ul>{problems.map((p, i) => (
            <li key={i}>{p.file && <button className="link" onClick={() => {
              setName(p.file);
              setJump(p.line);
            }}>{p.file}, line {p.line}</button>} {p.message}</li>))}</ul></div>}
          {name
            ? <><div className="filehead"><h2>{name}</h2><button onClick={remove}>Remove this file</button></div>
              <textarea ref={box} className="file" aria-label={name} spellCheck={false} autoCapitalize="off" autoCorrect="off" wrap="off" value={draft[name]}
                onChange={(e) => setDraft({ ...draft, [name]: e.target.value })} /></>
            : <p>No file yet. Add your files on the left.</p>}
          <button className="button" disabled={busy || !Object.keys(draft).length} onClick={use}>Find the faults</button>
          {started && <p className="hint">Your edits count only after you press Find the faults.</p>}
        </section>
      </div>
      <section className="collect">
        <h2>What to collect</h2>
        <div>{COLLECT.map(([where, what, lines]) => <div key={where}><p><b>{where}</b> ({what})</p><pre>{lines}</pre></div>)}</div>
        <p>“type” is your own word, such as workstation, phone or printer. In the checks, “from” and “to” hold a type, an asset or
          internet, and “expect” holds allow or deny.</p>
      </section>
    </>
  );
}
