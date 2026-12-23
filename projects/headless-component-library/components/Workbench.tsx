"use client";

import { useState } from "react";
import { check, clientNote } from "../lib/checks";
import { drafts as sample, type Draft } from "../lib/content";
import { library, specFor, type Source } from "../lib/model";
import { fieldPath, loadPage, raw, sourceNames } from "../lib/sources";
import { stress } from "../lib/stress";
import { components } from "./sections";

const widths = { Phone: 360, Tablet: 640, Desktop: 0 } as const;
type Width = keyof typeof widths;

export default function Workbench() {
  const [drafts, setDrafts] = useState<Draft[]>(sample);
  const [slug, setSlug] = useState("/");
  const [source, setSource] = useState<Source>("sanity");
  const [width, setWidth] = useState<Width>("Desktop");
  const [hard, setHard] = useState(false);
  const [selected, setSelected] = useState("home-hero");
  const [published, setPublished] = useState<Record<string, string>>({});

  const stored = drafts.find((d) => d.slug === slug)!;
  const draft = hard ? stress(stored) : stored;
  const page = loadPage(source, draft);
  const findings = check(page);
  const blockers = findings.filter((f) => f.level === "blocker").length;
  const section = page.sections.find((s) => s.id === selected) ?? page.sections[0];
  const block = draft.blocks.find((b) => b.id === section.id)!;
  const spec = specFor(section.kind);
  const snapshot = JSON.stringify(stored);
  const live = !hard && published[slug] === snapshot;

  const edit = (prop: string, value: string) =>
    setDrafts(drafts.map((d) => (d.slug !== slug ? d : {
      ...d,
      blocks: d.blocks.map((b) => (b.id !== section.id ? b : { ...b, values: { ...b.values, [prop]: value } })),
    })));

  const reset = () => {
    setDrafts(sample);
    setSlug("/");
    setSource("sanity");
    setWidth("Desktop");
    setHard(false);
    setSelected("home-hero");
    setPublished({});
  };

  const choose = <T extends string>(label: string, options: T[], value: T, pick: (v: T) => void, name: (v: T) => string = (v) => v) => (
    <fieldset>
      <legend>{label}</legend>
      {options.map((o) => (
        <button key={o} type="button" aria-pressed={o === value} onClick={() => pick(o)}>{name(o)}</button>
      ))}
    </fieldset>
  );

  return (
    <main>
      <header>
        <h1>One component library, any headless CMS</h1>
        <p>A client&apos;s marketing site is built from four reusable React components. Editors fill them from a headless CMS. Preview the page, fix what would break it, then publish. All content is invented.</p>
      </header>

      <div className="toolbar">
        {choose("Page", drafts.map((d) => d.slug), slug, (s) => { setSlug(s); setSelected(drafts.find((d) => d.slug === s)!.blocks[0].id); }, (s) => (s === "/" ? "Home" : "Pricing"))}
        {choose<Source>("Content source", ["sanity", "contentful"], source, setSource, (s) => sourceNames[s])}
        {choose<Width>("Preview width", ["Phone", "Tablet", "Desktop"], width, setWidth)}
        <label className="check"><input type="checkbox" checked={hard} onChange={(e) => setHard(e.target.checked)} /> Long content test</label>
        <button type="button" onClick={reset}>Reset sample data</button>
      </div>

      <div className={blockers ? "status status--bad" : "status status--ok"} role="status">
        <strong>{live ? "Published" : blockers ? `${blockers} ${blockers === 1 ? "problem blocks" : "problems block"} publishing` : "Ready to publish"}</strong>
        <button type="button" className="primary" disabled={blockers > 0 || hard || live} onClick={() => setPublished({ ...published, [slug]: snapshot })}>Publish</button>
      </div>

      <div className="columns">
        <section aria-label="Page preview">
          <h2>Preview of {slug}</h2>
          <div className="preview" style={{ maxWidth: widths[width] || "none" }}>
            {page.sections.map((s) => {
              const Component = components[s.kind];
              const bad = findings.some((f) => f.sectionId === s.id && f.level === "blocker");
              return (
                <div key={s.id} className={`block${s.id === section.id ? " block--on" : ""}${bad ? " block--bad" : ""}`}>
                  <button type="button" className="block__tag" onClick={() => setSelected(s.id)}>Edit {specFor(s.kind).component}</button>
                  <Component {...s.props} />
                </div>
              );
            })}
          </div>
        </section>

        <div>
          <section className="panel" aria-label="Checks">
            <h2>Checks before publish</h2>
            {findings.length === 0 && <p>Nothing to fix.</p>}
            <ul className="findings">
              {findings.map((f) => (
                <li key={f.sectionId + f.prop + f.message}>
                  <button type="button" onClick={() => f.sectionId && setSelected(f.sectionId)}>
                    <span className={`tag tag--${f.level}`}>{f.level}</span> {f.area}: {f.message}
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <section className="panel" aria-label="Editor">
            <h2>Edit {spec.component}</h2>
            {spec.props.map((p) => (
              <label key={p.name} className="field">
                <span>{p.label}{p.required ? " (required)" : ""}</span>
                <code>{fieldPath(source, p.name)}</code>
                {p.type === "long text" ? (
                  <textarea rows={p.name === "items" ? 4 : 2} value={block.values[p.name]} disabled={hard} onChange={(e) => edit(p.name, e.target.value)} />
                ) : (
                  <input value={block.values[p.name]} disabled={hard} onChange={(e) => edit(p.name, e.target.value)} />
                )}
              </label>
            ))}
            <details>
              <summary>Raw {sourceNames[source]} entry</summary>
              <pre>{JSON.stringify(raw(source, block), null, 2)}</pre>
            </details>
          </section>

          <section className="panel" aria-label="Note for the client">
            <h2>Note for the client, in plain words</h2>
            <pre className="note">{clientNote(page, findings)}</pre>
          </section>
        </div>
      </div>

      <section className="panel" aria-label="Component library">
        <h2>Component library</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Component</th><th>Usage guideline</th><th>Props (* required)</th><th>Used on</th></tr></thead>
            <tbody>
              {library.map((s) => (
                <tr key={s.kind}>
                  <th scope="row">{s.component}</th>
                  <td>{s.guideline}</td>
                  <td>{s.props.map((p) => `${p.name}${p.required ? "*" : ""}`).join(", ")}</td>
                  <td>{drafts.filter((d) => d.blocks.some((b) => b.kind === s.kind)).map((d) => d.slug).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
