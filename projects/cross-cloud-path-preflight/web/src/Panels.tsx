import { useState } from "react";
import type { Change, PathSpec, Reads, Report, Want } from "./types";
import { stripPlan } from "./strip";
import { count, short } from "./view";

export function Repair({ r, busy, use }: { r: NonNullable<Report["ways"]["repair"]>; busy: boolean; use: (c: Report["ways"]["planned"] | unknown) => void }) {
  return (
    <section className="panel" id="repair">
      <h2>{r.found ? `The repair: ${count(r.edits.length, "edit", "edits")}` : "No full repair found"}</h2>
      <p>
        {r.found
          ? "These edits were tried together against every path on your list, and all of them come out right."
          : r.edits.length
            ? `The best set of edits found makes ${r.good} of ${r.total} paths right. The rest needs a person.`
            : "This tool knows no edit that helps here. Open the path and read the last hop."}
      </p>
      <ol className="edits">
        {r.edits.map((e, i) => (
          <li key={i}>
            <h3>{e.title}</h3>
            <p>{e.why}</p>
            <pre>{e.code}</pre>
            {e.others.map((o, k) => (
              <p key={k} className="other">
                Would do as well: {o.title}. {o.why}{" "}
                <button disabled={busy} onClick={() => use(o.changes)}>
                  Use this one instead
                </button>
              </p>
            ))}
          </li>
        ))}
      </ol>
      {r.edits.length > 0 && (
        <button className="primary" disabled={busy} onClick={() => use(r.changes)}>
          {r.found ? "Use these edits" : "Use them anyway"}
        </button>
      )}
    </section>
  );
}

export function PlannedChanges({ r, busy, set, clear }: { r: Report; busy: boolean; set: (a: string, c: Change) => Promise<boolean>; clear: (a: string) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const edited = r.extra.length + r.changes.filter((c) => c.held || c.edited).length;
  const save = async (address: string, type: string) => {
    let values: unknown;
    try {
      values = JSON.parse(text);
    } catch {
      return setError("This is not readable JSON. Look for a missing comma or quote.");
    }
    if (typeof values !== "object" || values === null || Array.isArray(values)) return setError("The values must stay between { and }.");
    setError("");
    if (await set(address, { type, values: values as Record<string, unknown> })) setOpen(null);
  };
  return (
    <section>
      <h2>What the plan changes</h2>
      <p>
        {count(r.changes.length, "network change", "network changes")}. Hold one back or edit its values, and every path is checked again. {edited > 0 && <b>{count(edited, "resource differs", "resources differ")} from the plan now.</b>}
      </p>
      <ul className="changes">
        {r.changes.map((c) => (
          <li key={c.address} className={c.held ? "held" : ""}>
            <div className="row">
              <span className={`act ${c.action}`}>{{ create: "add", update: "change", delete: "destroy", replace: "replace" }[c.action] ?? c.action}</span>
              <code>{c.address}</code>
              {c.held && <span className="chip">held back</span>}
              {c.edited && <span className="chip">edited here</span>}
              <span className="push" />
              {c.held || c.edited ? (
                <button disabled={busy} onClick={() => clear(c.address)}>
                  {c.held ? "Put back" : "Undo edit"}
                </button>
              ) : (
                <button disabled={busy} onClick={() => set(c.address, { hold: true })}>
                  Hold back
                </button>
              )}
              {!c.held && c.values && (
                <button
                  disabled={busy}
                  onClick={() => {
                    setOpen(open === c.address ? null : c.address);
                    setText(JSON.stringify(c.values, (_, v) => (v === null ? undefined : v), 2));
                    setError("");
                  }}
                >
                  Edit values
                </button>
              )}
            </div>
            {open === c.address && (
              <div className="editor">
                <label>
                  Values of {c.address}
                  <textarea rows={14} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
                </label>
                {error && <p className="error">{error}</p>}
                <button className="primary" disabled={busy} onClick={() => save(c.address, c.type)}>
                  Check this edit
                </button>
                <button onClick={() => setOpen(null)}>Cancel</button>
              </div>
            )}
          </li>
        ))}
        {r.extra.map((x) => (
          <li key={x.address}>
            <div className="row">
              <span className="act create">{x.new ? "add" : "change"}</span>
              <code>{x.address}</code>
              <span className="chip">{x.new ? "added here" : "edited here"}</span>
              <span className="push" />
              <button disabled={busy} onClick={() => clear(x.address)}>
                {x.new ? "Remove" : "Undo edit"}
              </button>
            </div>
          </li>
        ))}
      </ul>
      {r.other_changes > 0 && <p className="muted">{count(r.other_changes, "other change", "other changes")} in this plan do not touch the network and were not looked at.</p>}
      {r.not_read.length > 0 && (
        <p className="warn">
          Not followed by this check: {r.not_read.slice(0, 12).map((n) => n.address).join(", ")}
          {r.not_read.length > 12 ? ` and ${r.not_read.length - 12} more` : ""}. They can carry or stop traffic too. Look at them yourself.
        </p>
      )}
    </section>
  );
}

export function AddPath({ places, busy, add }: { places: string[]; busy: boolean; add: (p: PathSpec) => Promise<boolean> }) {
  const empty = { name: "", from: "", to: "", port: "443", want: "open" as Want, fresh: false };
  const [f, setF] = useState(empty);
  const [error, setError] = useState("");
  const save = async () => {
    const port = Number(f.port);
    if (!f.from) return setError("Choose where the path starts.");
    if (!f.to.trim()) return setError("Say where the path ends: an address, a name or a resource.");
    if (!Number.isInteger(port) || port < 1 || port > 65535) return setError("The port must be a number from 1 to 65535.");
    setError("");
    const name = f.name.trim() || `${short(f.from)} to ${short(f.to.trim())}`;
    if (await add({ name, from: [f.from], to: f.to.trim(), port, want: f.want, new: f.want === "open" && f.fresh, impact: "", owner: "" })) setF(empty);
  };
  return (
    <details className="panel">
      <summary>Add a path</summary>
      <div className="form">
        <label>
          Name
          <input value={f.name} maxLength={120} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="What the business calls it" />
        </label>
        <label>
          From
          <select value={f.from} onChange={(e) => setF({ ...f, from: e.target.value })}>
            <option value="">Choose a subnet or machine</option>
            {places.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
        <label>
          To
          <input value={f.to} list="places" maxLength={300} onChange={(e) => setF({ ...f, to: e.target.value })} placeholder="10.20.1.10, a host name or a resource" />
          <datalist id="places">
            {places.map((p) => (
              <option key={p} value={p} />
            ))}
          </datalist>
        </label>
        <label>
          TCP port
          <input value={f.port} inputMode="numeric" maxLength={5} onChange={(e) => setF({ ...f, port: e.target.value })} />
        </label>
        <label>
          Should be
          <select value={f.want} onChange={(e) => setF({ ...f, want: e.target.value as Want })}>
            <option value="open">open</option>
            <option value="closed">closed</option>
          </select>
        </label>
        {f.want === "open" && (
          <label className="tick">
            <input type="checkbox" checked={f.fresh} onChange={(e) => setF({ ...f, fresh: e.target.checked })} /> New with this change
          </label>
        )}
      </div>
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={busy} onClick={save}>
        Add and check
      </button>
    </details>
  );
}

export function PathsJson({ paths, busy, use }: { paths: PathSpec[]; busy: boolean; use: (p: PathSpec[]) => Promise<boolean> }) {
  const plainPaths = () => JSON.stringify(paths, null, 1);
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState("");
  return (
    <details className="panel">
      <summary>Paths as JSON, to keep beside your Terraform code</summary>
      <label>
        List of paths
        <textarea rows={12} spellCheck={false} value={text ?? plainPaths()} onChange={(e) => setText(e.target.value)} />
      </label>
      {error && <p className="error">{error}</p>}
      <button
        disabled={busy || text === null}
        onClick={async () => {
          try {
            const list = JSON.parse(text ?? "");
            if (!Array.isArray(list)) throw new Error();
            setError("");
            if (await use(list)) setText(null);
          } catch {
            setError("This is not a readable JSON list of paths.");
          }
        }}
      >
        Use these paths
      </button>
    </details>
  );
}

export function OwnPlan({ reads, busy, use, close }: { reads: Reads; busy: boolean; use: (plan: unknown, note: string) => Promise<boolean>; close: () => void }) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const load = async (raw: string) => {
    setError("");
    let doc: unknown;
    try {
      doc = JSON.parse(raw);
    } catch {
      return setError("This is not readable JSON. The binary plan file does not work here; use the output of terraform show -json.");
    }
    try {
      const { plan, kept, seen } = stripPlan(doc, reads);
      await use(plan, `Your plan: ${kept} of ${seen} resources are about the network and were sent for the check.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "This plan cannot be read.");
    }
  };
  return (
    <section className="panel" id="own">
      <h2>Use your own plan</h2>
      <pre>{"terraform plan -out=plan.bin\nterraform show -json plan.bin > plan.json"}</pre>
      <p>Your browser first drops everything the check does not read, such as keys, passwords, user data and most tags. The rest (names, addresses, routes and rules) goes to the server, is checked in memory and is not stored.</p>
      <label>
        Plan file
        <input
          type="file"
          accept=".json,application/json"
          disabled={busy}
          onChange={async (e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (!f) return;
            if (f.size > 150_000_000) return setError("This file is larger than 150 MB. Check one workspace at a time.");
            load(await f.text());
          }}
        />
      </label>
      <label>
        Or paste it
        <textarea rows={5} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} placeholder='{"format_version": "1.2", "resource_changes": [ ...' />
      </label>
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={busy || !text.trim()} onClick={() => load(text)}>
        Check this plan
      </button>
      <button onClick={close}>Cancel</button>
    </section>
  );
}
