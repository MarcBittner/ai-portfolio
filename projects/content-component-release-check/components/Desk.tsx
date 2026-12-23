"use client";
import { useState } from "react";
import { contentModel, sampleEntries, type PlacedEntry } from "@/lib/content";
import { changes, checkRelease, CURRENT_VERSION, mapEntry, type ChangeId, type Release } from "@/lib/release";
import { library } from "./library";

const start: Release = { changes: ["rename-price", "require-image-alt"], adapters: [] };
const toggle = (list: ChangeId[], id: ChangeId) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);

function Rendered({ entry, release }: { entry: PlacedEntry; release: Release }) {
  const { component, props, errors } = mapEntry(entry, release);
  const Component = library[component];
  return (
    <div className={errors.length ? "frame bad" : "frame"}>
      <Component {...props} />
      {errors.map((e) => (
        <p className="err" key={e.reason}>{e.reason}</p>
      ))}
    </div>
  );
}

export function Desk() {
  const [release, setRelease] = useState<Release>(start);
  const [entries, setEntries] = useState(sampleEntries);
  const [selected, setSelected] = useState("plan-home");

  const result = checkRelease(entries, release);
  const entry = entries.find((e) => e.sys.id === selected)!;
  const model = contentModel[entry.sys.contentType.sys.id];

  const edit = (field: string, value: string) =>
    setEntries(entries.map((e) => (e.sys.id === selected ? { ...e, fields: { ...e.fields, [field]: value } } : e)));
  const reset = () => {
    setRelease(start);
    setEntries(sampleEntries);
    setSelected("plan-home");
  };

  return (
    <main>
      <header>
        <h1>Will this component release break the live site?</h1>
        <p>
          Library {CURRENT_VERSION} is live. Pick the changes for the next release. Every Contentful entry is checked on
          every surface that shows it. All content is invented.
        </p>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <div className="top">
        <section className="panel">
          <h2>Changes in this release</h2>
          {changes.map((c) => {
            const picked = release.changes.includes(c.id);
            return (
              <div className="change" key={c.id}>
                <label>
                  <input type="checkbox" checked={picked} onChange={() => setRelease({ ...release, changes: toggle(release.changes, c.id) })} />
                  <span>{c.label}</span>
                  <span className={`lvl ${c.level}`}>{c.level}</span>
                </label>
                {picked && c.adapter && (
                  <label className="adapter">
                    <input
                      type="checkbox"
                      checked={release.adapters.includes(c.id)}
                      onChange={() => setRelease({ ...release, adapters: toggle(release.adapters, c.id) })}
                    />
                    <span>Add adapter: {c.adapter}</span>
                  </label>
                )}
              </div>
            );
          })}
        </section>

        <section className={`panel verdict ${result.canShip ? "go" : "stop"}`} aria-live="polite">
          <h2>{result.canShip ? "Safe to release" : "Blocked: do not release"}</h2>
          <p className="version">
            {CURRENT_VERSION} → <strong>{result.version}</strong> ({result.level === "none" ? "no changes" : result.level})
          </p>
          <p>
            {result.canShip
              ? "Every entry renders on every surface."
              : `${result.broken} ${result.broken === 1 ? "entry" : "entries"} would break, seen on: ${result.surfaces.join(", ")}.`}
          </p>
          <h4>Release notes</h4>
          <ul>
            {result.notes.length ? result.notes.map((n) => <li key={n}>{n}</li>) : <li>Nothing to release.</li>}
          </ul>
        </section>
      </div>

      <section className="panel">
        <h2>Live content</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Entry</th><th>Content type</th><th>Shown on</th><th>After release</th></tr>
            </thead>
            <tbody>
              {entries.map((e) => {
                const problems = result.problems.filter((p) => p.entryId === e.sys.id);
                return (
                  <tr key={e.sys.id} className={e.sys.id === selected ? "sel" : ""}>
                    <td><button className="link" onClick={() => setSelected(e.sys.id)}>{e.title}</button></td>
                    <td>{contentModel[e.sys.contentType.sys.id].name}</td>
                    <td>{e.surfaces.join(", ")}</td>
                    <td className={problems.length ? "bad" : "ok"}>{problems.length ? problems.map((p) => p.reason).join("; ") : "Renders"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <div className="bottom">
        <section className="panel">
          <h2>Edit entry: {entry.title}</h2>
          {model.fields.map((f) => (
            <label className="field" key={f.id}>
              <span>{f.id}{f.required ? " (required)" : ""}</span>
              {f.options ? (
                <select value={entry.fields[f.id] ?? ""} onChange={(ev) => edit(f.id, ev.target.value)}>
                  {f.options.map((o) => <option key={o} value={o}>{o || "none"}</option>)}
                </select>
              ) : (
                <input value={entry.fields[f.id] ?? ""} onChange={(ev) => edit(f.id, ev.target.value)} />
              )}
            </label>
          ))}
        </section>
        <section className="panel">
          <h2>Live today ({CURRENT_VERSION})</h2>
          <Rendered entry={entry} release={{ changes: [], adapters: [] }} />
          <h2>After release ({result.version})</h2>
          <Rendered entry={entry} release={release} />
        </section>
      </div>
    </main>
  );
}
