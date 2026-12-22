"use client";

import { useEffect, useState } from "react";
import { sample } from "@/lib/reply";
import { TICKETS, type Ticket } from "@/lib/tickets";
import { loadPage, type Get, type Page, type Settings } from "@/lib/view";
import { Preview } from "./Preview";

const get: Get = async (path) => {
  const res = await fetch(path, { cache: "no-store" });
  return { status: res.status, body: await res.json() };
};

const CONTROLS: { key: keyof Settings; label: string; options: [string, string][] }[] = [
  { key: "token", label: "Access token", options: [["public", "public"], ["preview", "preview"]] },
  { key: "version", label: "version", options: [["published", "published"], ["draft", "draft"]] },
  { key: "resolve", label: "resolve_relations", options: [["", "(none)"], ["featured.posts", "featured.posts"], ["featured.posts,post.author", "featured.posts,post.author"]] },
  { key: "language", label: "language", options: [["en", "en (default)"], ["de", "de"]] },
  { key: "cv", label: "cv (cache version)", options: [["latest", "not sent"], ["pinned", "1001, saved at build"]] },
  { key: "mapKey", label: "Component map key", options: [["testimonials", "testimonials"], ["testimonial", "testimonial"]] },
  { key: "authors", label: "Author lookup", options: [["none", "none"], ["second-request", "second request (by_uuids)"]] },
];

type Answer = { text: string; source: string; checked: string };

export function Desk() {
  const [ticket, setTicket] = useState<Ticket>(TICKETS[0]);
  const [settings, setSettings] = useState<Settings>(TICKETS[0].start);
  const [result, setResult] = useState<{ page: Page; settings: Settings; id: string } | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [solved, setSolved] = useState<string[]>([]);

  async function run(t: Ticket, s: Settings) {
    const page = await loadPage(t.slug, s, get);
    setResult({ page, settings: s, id: t.id });
    setAnswer(null);
    if (t.passes(page, s)) setSolved((done) => (done.includes(t.id) ? done : [...done, t.id]));
  }

  useEffect(() => {
    void run(TICKETS[0], TICKETS[0].start);
  }, []);

  function open(t: Ticket) {
    setTicket(t);
    setSettings(t.start);
    setResult(null);
    setAnswer(null);
    void run(t, t.start);
  }

  async function draft() {
    setBusy(true);
    try {
      const res = await fetch("/api/reply", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ id: ticket.id }) });
      setAnswer(await res.json());
    } finally {
      setBusy(false);
    }
  }

  const current = result && result.id === ticket.id ? result : null;
  const fixed = current ? ticket.passes(current.page, current.settings) : false;

  return (
    <main>
      <header>
        <h1>A developer is stuck on a headless CMS. Unstick them.</h1>
        <p>Six community questions about a Next.js site fed by a content REST API. Reproduce each one, change the request or the code, then answer with a sample that works.</p>
      </header>
      <div className="layout">
        <nav aria-label="Questions">
          {TICKETS.map((t) => (
            <button key={t.id} className={t.id === ticket.id ? "on" : ""} onClick={() => open(t)}>
              <small>{t.channel}</small>
              {t.title}
              {solved.includes(t.id) && <em>fixed</em>}
            </button>
          ))}
        </nav>
        <div className="work">
          <section className="card">
            <p className="who">
              {ticket.who} · {ticket.channel}
            </p>
            <p className="msg">{ticket.message}</p>
            <p>
              <b>Done when:</b> {ticket.want}
            </p>
          </section>
          <section className="card">
            <h2>Their setup</h2>
            <div className="controls">
              {CONTROLS.map((c) => (
                <label key={c.key}>
                  {c.label}
                  <select aria-label={c.label} value={settings[c.key]} onChange={(e) => setSettings({ ...settings, [c.key]: e.target.value } as Settings)}>
                    {c.options.map(([v, text]) => (
                      <option key={v} value={v}>
                        {text}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <button className="primary" onClick={() => void run(ticket, settings)}>
              Run their page
            </button>
          </section>
          {current && (
            <section className="card">
              <h2>
                What their visitors see <span className={fixed ? "badge ok" : "badge bad"}>{fixed ? "Fixed" : "Still broken"}</span>
              </h2>
              <Preview page={current.page} />
              <p className="label">Requests sent</p>
              {current.page.requests.map((r) => (
                <code key={r} className="req">
                  GET {r}
                </code>
              ))}
              <details>
                <summary>API response</summary>
                <pre>{JSON.stringify(current.page.raw, null, 2)}</pre>
              </details>
            </section>
          )}
          {fixed && current && (
            <section className="card">
              <h2>Answer {ticket.who}</h2>
              <p>
                <b>Cause:</b> {ticket.cause}
              </p>
              <button className="primary" onClick={() => void draft()} disabled={busy}>
                {busy ? "Drafting…" : "Draft reply with AI"}
              </button>
              {answer && (
                <div className="answer">
                  <p>{answer.text}</p>
                  <small>
                    {answer.source}. Check: {answer.checked}.
                  </small>
                </div>
              )}
              <p className="label">Code sample that goes with the reply</p>
              <pre>{sample(ticket, current.settings)}</pre>
            </section>
          )}
          <section className="card">
            <h2>What to write or report next</h2>
            {solved.length === 0 ? (
              <p>Fix a question and it lands here as content to write, or a gap to report to the product team.</p>
            ) : (
              <ul>
                {TICKETS.filter((t) => solved.includes(t.id)).map((t) => (
                  <li key={t.id}>
                    {t.topic}
                    {t.gap && <p className="gap">Product gap: {t.gap}</p>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
      <footer>Tidewell Coffee, the developers and the content API are invented for this demo.</footer>
    </main>
  );
}
