"use client";

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { CUSTOMERS, garment } from "@/lib/data";
import type { runEval } from "@/lib/evalset";
import { LABEL, type buildBox, type checkSend } from "@/lib/fit";
import type { Reading } from "@/lib/llm";
import type { Category, Customer, Note, Signal } from "@/lib/types";

type BoxResponse = ReturnType<typeof buildBox> & { signals: Signal[]; reading: Reading | null };
type SendResponse = ReturnType<typeof checkSend>;
type Row = { approved: boolean; overrideReason: string };

async function post<T>(url: string, payload: unknown): Promise<T> {
  const res = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) });
  if (!res.ok && res.status !== 422) throw new Error(`Request failed (${res.status})`);
  return res.json();
}

const card = "rounded-xl border border-stone-200 bg-white p-4 shadow-sm";
const primary = "rounded-lg bg-rose-700 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-800 disabled:opacity-40";
const quiet = "rounded-full border border-stone-300 bg-white px-3 py-1 text-sm hover:border-rose-700";
const words = (s: string) => s.replace("_", " ");

export default function Desk({ evaluation }: { evaluation: ReturnType<typeof runEval> }) {
  const [who, setWho] = useState(CUSTOMERS[0]);
  const [useModel, setUseModel] = useState(true);
  return (
    <main className="mx-auto max-w-5xl space-y-5 p-4 sm:p-6">
      <header className="space-y-2">
        <h1 className="text-2xl font-bold sm:text-3xl">Petite Fit Box Desk</h1>
        <p className="max-w-3xl text-stone-600">
          A customer says what did not fit. The next box changes to match, and a stylist approves it before it ships. For shoppers 5 ft 4 in
          and under. All people and clothes here are sample data.
        </p>
      </header>
      <div className="flex flex-wrap items-center gap-2">
        {CUSTOMERS.map((c) => (
          <button key={c.id} onClick={() => setWho(c)} aria-pressed={c.id === who.id}
            className={c.id === who.id ? "rounded-full bg-stone-900 px-3 py-1 text-sm font-medium text-white" : quiet}>
            {c.name}, {c.height}
          </button>
        ))}
        <label className="ml-auto flex items-center gap-2 text-sm">
          <input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} />
          Use the language model to read notes
        </label>
      </div>
      <Session key={who.id} who={who} useModel={useModel} />
      <details className={card}>
        <summary className="cursor-pointer font-semibold">How well do the built-in rules read notes? ({evaluation.cases} labelled notes)</summary>
        <table className="mt-3 w-full max-w-md text-left text-sm">
          <thead>
            <tr><th className="py-1">Fit area</th><th>Signals in set</th><th>Found</th><th>Wrong</th></tr>
          </thead>
          <tbody>
            {evaluation.rows.map((r) => (
              <tr key={r.area} className="border-t border-stone-100">
                <td className="py-1">{LABEL[r.area]}</td><td>{r.expected}</td><td>{r.found}</td><td>{r.wrong}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-sm text-stone-600">
          Computed on page build from the rules reader only, not the model. The misses are phrasings with no fit word in them, such as
          &ldquo;I had to roll them up twice&rdquo;.
        </p>
      </details>
      <footer className="pb-6 text-sm text-stone-500">
        <a className="underline" href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/petite-fit-box-desk">
          Code and technical details
        </a>
      </footer>
    </main>
  );
}

function Session({ who, useModel }: { who: Customer; useModel: boolean }) {
  const [notes, setNotes] = useState<Note[]>([]);
  const [itemId, setItemId] = useState(who.samples[0].itemId);
  const [text, setText] = useState(who.samples[0].text);
  const [swaps, setSwaps] = useState<Partial<Record<Category, string>>>({});
  const [rows, setRows] = useState<Record<string, Row>>({});

  const box = useQuery({
    queryKey: ["box", who.id, notes],
    queryFn: () => post<BoxResponse>("/api/box", { customerId: who.id, notes, useModel }),
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  });
  const send = useMutation({
    mutationFn: (decisions: unknown) => post<SendResponse>("/api/send", { customerId: who.id, notes, signals: box.data?.signals, decisions }),
  });

  const data = box.data;
  const picks = data
    ? data.box.map((best) => data.options[best.garment.category].find((p) => p.garment.id === swaps[best.garment.category]) ?? best)
    : [];
  const row = (id: string): Row => rows[id] ?? { approved: false, overrideReason: "" };
  const edit = (id: string, patch: Partial<Row>) => {
    send.reset();
    setRows((r) => ({ ...r, [id]: { ...row(id), ...patch } }));
  };
  const submit = () => send.mutate(picks.map((p) => ({ itemId: p.garment.id, ...row(p.garment.id) })));
  const addNote = () => {
    send.reset();
    setSwaps({});
    setRows({});
    setNotes((n) => [...n.filter((x) => x.itemId !== itemId), { itemId, text }].slice(-6));
  };

  return (
    <>
      <section className={card} aria-labelledby="feedback">
        <h2 id="feedback" className="font-semibold">1. What {who.name.split(" ")[0]} said about her last box</h2>
        <p className="text-sm text-stone-600">{who.summary}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {who.samples.map((s) => (
            <button key={s.label} className={quiet} onClick={() => { setItemId(s.itemId); setText(s.text); }}>{s.label}</button>
          ))}
        </div>
        <div className="mt-3 grid gap-2 sm:grid-cols-[14rem_1fr_auto]">
          <select aria-label="Item" value={itemId} onChange={(e) => setItemId(e.target.value)} className="rounded-lg border border-stone-300 bg-white p-2 text-sm">
            {who.lastBox.map((id) => <option key={id} value={id}>{garment(id)!.name}</option>)}
          </select>
          <textarea aria-label="Her note" value={text} onChange={(e) => setText(e.target.value)} maxLength={400} rows={2}
            className="rounded-lg border border-stone-300 p-2 text-sm" />
          <button className={primary} onClick={addNote} disabled={!text.trim() || box.isFetching}>
            {box.isFetching ? "Reading…" : "Read feedback"}
          </button>
        </div>
        {box.error && <p role="alert" className="mt-2 text-sm text-rose-700">{box.error.message}</p>}
        {data?.reading && (
          <div className="mt-3 text-sm" data-testid="reading">
            <p className="text-stone-500">Latest note read by: <strong>{data.reading.source}</strong></p>
            <ul className="mt-1 space-y-1">
              {data.signals.map((s, i) => (
                <li key={i}>
                  <span className="rounded bg-rose-50 px-2 py-0.5 font-medium text-rose-900">
                    {LABEL[s.area]}: {s.strong && s.direction !== "good" ? "much " : ""}{words(s.direction)}
                  </span>{" "}
                  <span className="text-stone-500">from &ldquo;{s.evidence}&rdquo;</span>
                </li>
              ))}
              {!data.signals.length && <li>No fit signal found, so the box stays as it was.</li>}
            </ul>
            {data.reading.rejected.length > 0 && (
              <p className="mt-1 text-amber-800">Model claims thrown out by the checks: {data.reading.rejected.join("; ")}</p>
            )}
          </div>
        )}
      </section>

      {data && data.moves.length > 0 && (
        <section className={card} aria-labelledby="changes" data-testid="changes">
          <h2 id="changes" className="font-semibold">2. What changed</h2>
          <ul className="mt-2 text-sm">
            {data.moves.map((m, i) => <li key={i}>Her {LABEL[m.area]} target: {m.from} in → <strong>{m.to} in</strong></li>)}
          </ul>
          <ul className="mt-2 space-y-1 text-sm">
            {data.changes.map((c) => (
              <li key={c.category}>
                <s className="text-stone-400">{c.from}</s> → <strong>{c.to}</strong>
                <span className="text-stone-500"> (the old pick: {c.why})</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="box" className="space-y-3">
        <h2 id="box" className="font-semibold">3. Stylist review of the next box</h2>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data && picks.map((p) => {
            const id = p.garment.id;
            const category = p.garment.category;
            return (
              <li key={category} className={`${card} flex flex-col gap-2 ${p.problems.length ? "border-amber-500" : ""}`}>
                <p className="text-xs uppercase tracking-wide text-stone-500">{category}</p>
                <p className="font-medium">{p.garment.name}</p>
                <ul className="text-sm text-stone-600">{p.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                {p.problems.map((x) => <p key={x} className="text-sm font-medium text-amber-800">Fit risk: {x}</p>)}
                <select aria-label={`Swap ${category}`} value={id}
                  onChange={(e) => { send.reset(); setSwaps((s) => ({ ...s, [category]: e.target.value })); }}
                  className="mt-auto rounded-lg border border-stone-300 bg-white p-1 text-sm">
                  {data.options[category].map((o) => (
                    <option key={o.garment.id} value={o.garment.id}>{o.garment.name}{o.problems.length ? " (fit risk)" : ""}</option>
                  ))}
                </select>
                {p.problems.length > 0 && (
                  <input aria-label={`Reason to ship ${p.garment.name}`} placeholder="Why ship it anyway?" value={row(id).overrideReason}
                    onChange={(e) => edit(id, { overrideReason: e.target.value })} className="rounded-lg border border-amber-500 p-1 text-sm" />
                )}
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={row(id).approved} onChange={(e) => edit(id, { approved: e.target.checked })} />
                  Approve
                </label>
              </li>
            );
          })}
        </ul>
        <div className="flex flex-wrap gap-2">
          <button className={quiet} disabled={!data} onClick={() => { send.reset(); setRows((r) => Object.fromEntries(picks.map((p) => [p.garment.id, { overrideReason: r[p.garment.id]?.overrideReason ?? "", approved: true }]))); }}>
            Approve all
          </button>
          <button className={primary} disabled={!data || send.isPending || box.isFetching} onClick={submit}>Send box</button>
        </div>
        {send.data && (
          <div role="status" data-testid="send-result"
            className={`rounded-lg p-3 text-sm ${send.data.ok ? "bg-emerald-50 text-emerald-900" : "bg-amber-50 text-amber-900"}`}>
            <p className="font-semibold">{send.data.ok ? "Box cleared to ship (demo: nothing is sent)." : "Not sent."}</p>
            <ul>
              {send.data.blocks.map((b) => <li key={b}>{b}</li>)}
              {send.data.ok && send.data.overrides.map((o) => <li key={o.item}>Recorded override on {o.item}: &ldquo;{o.reason}&rdquo; ({o.problem})</li>)}
            </ul>
          </div>
        )}
      </section>
    </>
  );
}
