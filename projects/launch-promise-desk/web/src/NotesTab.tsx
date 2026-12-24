import { useState } from "react";
import { DealForm } from "./DealForm";
import { MAX_DEALS } from "./board";
import { showDate } from "./calendar";
import type { Board, Channel, Deal } from "./types";
import { itemName } from "./view";

interface Reading {
  source: "model" | "rules";
  label: string;
  note: string;
  fields: Record<string, { value: string | number; quote: string; by: string }>;
  items: { kind: "language" | "channel" | "system"; id: string; when: "first" | "later"; quote: string; by: string }[];
  dropped: string[];
}

const EN = `Customer: Walnut Grocers
Call notes. Supermarket chain, 60 shops across Kazakhstan.
The agent should answer shoppers in Kazakh and Russian. Chat first, voice can come in a second release.
It has to connect to our CRM; no ERP needed.
Must be live by {date}. Contract would be $150,000 a year.`;
const RU = `Клиент: Ореховый Базар
Сеть магазинов в Узбекистане. Нужен чат на узбекском и русском, голос можно позже.
Подключить CRM.
Запуск до {date}. Договор 120 тыс. долларов в год.`;
const NAMES: Record<string, string> = { name: "Customer", market: "Country", askedDate: "Asked to go live", value: "Yearly value", penaltyPerWeek: "Penalty per week", hosting: "Hosting", stage: "Stage" };

export function NotesTab({ board, add }: { board: Board; add: (d: Deal) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reading, setReading] = useState<Reading | null>(null);
  const [round, setRound] = useState(0);
  const full = board.deals.length >= MAX_DEALS;

  const sample = (template: string, locale: string) => {
    const d = new Date(Date.parse(board.asOf) + 95 * 86400000);
    setText(template.replace("{date}", d.toLocaleDateString(locale, { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).replace(" г.", "")));
    setReading(null);
  };
  const read = async () => {
    setBusy(true);
    setError("");
    setReading(null);
    try {
      const options = (kind: string) => board.capabilities.filter((c) => c.kind === kind).map((c) => ({ id: c.id.slice(4), name: c.name }));
      const r = await fetch("/api/read-notes", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({
        text, asOf: board.asOf, catalogue: { markets: board.markets.map(({ id, name }) => ({ id, name })), languages: board.languages, systems: options("system") } }) });
      if (r.status === 422) throw new Error("The notes have to be between 1 and 8,000 characters.");
      if (!r.ok) throw new Error();
      setReading(await r.json());
      setRound((n) => n + 1);
    } catch (e) {
      setError(e instanceof Error && e.message.startsWith("The notes") ? e.message : "The server did not answer. Try again, or fill in the form by hand.");
    }
    setBusy(false);
  };

  const pick = (kind: string) => reading?.items.filter((i) => i.kind === kind).map((i) => i.id) ?? [];
  const f = reading?.fields ?? {};
  const deal: Deal = {
    id: `c${Date.now()}`, name: String(f.name?.value ?? ""), market: String(f.market?.value ?? board.markets[0]?.id ?? ""), stage: f.stage?.value === "signed" ? "signed" : "open",
    languages: pick("language"), channels: pick("channel") as Channel[], systems: pick("system"), hosting: f.hosting ? "customer-site" : "rule",
    askedDate: String(f.askedDate?.value ?? ""), value: Number(f.value?.value ?? 0), chance: 50, penaltyPerWeek: Number(f.penaltyPerWeek?.value ?? 0), toleranceWeeks: 2,
    canFollow: reading?.items.filter((i) => i.when === "later").map((i) => ({ item: `${i.kind}:${i.id}`, price: 0 })) ?? [], doneSteps: [],
  };
  const missing = ["name", "market", "askedDate", "value"].filter((k) => !f[k]).map((k) => NAMES[k]);
  const shown = (key: string, value: string | number) => (key === "market" ? board.markets.find((m) => m.id === value)?.name ?? value : key === "askedDate" ? showDate(String(value)) : typeof value === "number" ? `$${value.toLocaleString("en-US")}` : value === "customer-site" ? "Customer's own servers" : value);

  return (
    <>
      <section className="head"><div><h1>What did they ask for on the call?</h1><p>Paste the notes in English or Russian. You see which words each requirement came from, correct it, and add the customer to the plan.</p></div></section>
      <section className="panel">
        <label className="field"><span>Call notes</span><textarea rows={9} maxLength={8000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Customer: ..." /></label>
        <div className="row">
          <button className="primary" disabled={busy || !text.trim()} onClick={read}>{busy ? "Reading…" : "Read the notes"}</button>
          <button onClick={() => sample(EN, "en-GB")}>Use the English sample</button><button onClick={() => sample(RU, "ru-RU")}>Use the Russian sample</button>
        </div>
        <p className="quiet">Leave out personal details: when a model is connected, the notes are sent to it. They are not stored on the server.</p>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      {reading && <section className="panel">
        <p className="source"><span className={`tag ${reading.source}`}>{reading.source === "model" ? `Read by a model (${reading.label})` : "Read by keyword rules, no model"}</span> {reading.note}.</p>
        <div className="scroll"><table className="cards"><thead><tr><th>Requirement</th><th>Value</th><th>From these words</th><th>Found by</th></tr></thead><tbody>
          {Object.entries(f).map(([k, v]) => <tr key={k}><td>{NAMES[k] ?? k}</td><td data-label="Value"><strong>{shown(k, v.value)}</strong></td><td className="quote" data-label="From these words">“{v.quote}”</td><td data-label="Found by">{v.by}</td></tr>)}
          {reading.items.map((i) => <tr key={i.kind + i.id}><td>{i.kind[0].toUpperCase() + i.kind.slice(1)}</td><td data-label="Value"><div><strong>{itemName(board, `${i.kind}:${i.id}`)}</strong>{i.when === "later" && " (could follow later)"}</div></td><td className="quote" data-label="From these words">“{i.quote}”</td><td data-label="Found by">{i.by}</td></tr>)}
        </tbody></table></div>
        {missing.length > 0 && <p><strong>Not in the notes, please fill in:</strong> {missing.join(", ")}.</p>}
        {reading.dropped.length > 0 && <div className="dropped"><strong>Left out by the checks</strong><ul>{reading.dropped.map((x, i) => <li key={i}>{x}</li>)}</ul></div>}
        <h2>Check and add</h2>
        <p className="quiet">The chance to win (50%) and the weeks late they accept (2) are starting guesses. Change them to what you know.</p>
        {full ? <p className="error">The board holds {MAX_DEALS} customers. Remove one first.</p> : <DealForm key={round} board={board} start={deal} save="Add to the plan" onSave={add} />}
      </section>}
    </>
  );
}
