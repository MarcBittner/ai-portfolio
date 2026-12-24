import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import type { Desk, Draft, Flag, Group, Outcome, Piece, Row } from "./api";

const key = (r: Row) => `${r.client.id}/${r.piece.sku}`;
const first = (name: string) => name.split(" ")[0] ?? name;
const dollars = (cents: number) => `$${(cents / 100).toLocaleString("en-US")}`;
const piece = (p: Piece) => `${p.name}, size ${p.size}`;
const day = (iso: string, more: Intl.DateTimeFormatOptions = {}) => new Date(iso).toLocaleString("en-GB", { timeZone: "UTC", weekday: "short", day: "numeric", month: "short", ...more });
const people = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const reportId = () => `till-${Date.now()}-${Math.floor(Math.random() * 1e6)}`;

const titles: Record<Group, string> = {
  BROKEN: "Promise broken", UPDATE: "Owes the client an update", NOW: "Text now", HELD: "Texted, piece on hold", WAITS: "Waiting for a piece", NOT_NOW: "Do not text",
};

function headline(desk: Desk): string {
  const of = (g: Group) => desk.rows.filter((r) => r.group === g);
  const broken = of("BROKEN");
  if (broken[0]) return `${first(broken[0].client.name)}'s ${broken[0].piece.name} was sold. ${broken.length === 1 ? "One promise is" : `${broken.length} promises are`} broken.`;
  if (of("UPDATE")[0]) return `${first(of("UPDATE")[0]!.client.name)} does not know about the new day yet.`;
  const now = of("NOW").length;
  return now ? `${people(now, "client", "clients")} can hear about the new arrivals now.` : "Nobody is left to text about the new arrivals.";
}

/** What to press next, for the client on top of the list. */
function step(desk: Desk): string {
  const top = desk.rows[0];
  const name = first(top?.client.name ?? "");
  if (top?.group === "BROKEN") return `Open ${name}, then move a piece from ${desk.otherStore} or send an apology.`;
  if (top?.group === "UPDATE") return `Open ${name}, read the text and press "Send the new day".`;
  if (top?.group === "NOW") return `Open ${name}, read the text and press "Send and hold the piece".`;
  return `Press "Deliver 1" under Stock in the store, or "Reset sample data" to start again.`;
}

/** The answer to a press, shown next to the button that was pressed. */
type Place = "pane" | "turns" | "stock" | "form";
interface Said { ok: boolean; message: string; flags: Flag[]; place: Place }

function Answer({ said, place }: { said: Said | undefined; place: Place }) {
  if (said?.place !== place) return null;
  return (
    <div className={said.ok ? "said good" : "said bad"} role="status">
      <p>{said.message}</p>
      {said.flags.length > 0 && <ul>{said.flags.map((f) => <li key={f.quote + f.problem}>{f.quote && <q>{f.quote}</q>} {f.problem}</li>)}</ul>}
    </div>
  );
}

export function App() {
  const [desk, setDesk] = useState<Desk>();
  const [chosen, setChosen] = useState<string>();
  const [said, setSaid] = useState<Said>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string>();
  const pane = useRef<HTMLElement>(null);

  const refresh = useCallback(() => api.loadDesk().then((d) => { setDesk(d); setFailed(undefined); }).catch((e: Error) => setFailed(e.message)), []);
  useEffect(() => { void refresh(); }, [refresh]);
  // Remember the first client by name, or the pane would jump to somebody else as soon as they are texted.
  useEffect(() => { if (!chosen && desk?.rows[0]) setChosen(key(desk.rows[0])); }, [chosen, desk]);
  useEffect(() => {
    const back = () => { if (!document.hidden) void refresh(); };
    document.addEventListener("visibilitychange", back);
    return () => document.removeEventListener("visibilitychange", back);
  }, [refresh]);

  const forget = useCallback(() => setSaid(undefined), []);
  const showPane = () => { if (matchMedia("(max-width: 860px)").matches) pane.current?.scrollIntoView({ behavior: "smooth" }); };
  const act = useCallback(async (work: () => Promise<Outcome>, place: Place = "pane") => {
    if (busy) return undefined;
    setBusy(true);
    try {
      const outcome = await work();
      setDesk(outcome.desk);
      setSaid({ ...outcome, place });
      if (place === "pane") showPane();
      return outcome;
    } catch (e) {
      setSaid({ ok: false, message: (e as Error).message, flags: [], place });
      return undefined;
    } finally {
      setBusy(false);
    }
  }, [busy]);

  if (!desk) return <main><h1>{failed ?? "Loading the desk..."}</h1>{failed && <button onClick={() => void refresh()}>Try again</button>}</main>;

  const row = desk.rows.find((r) => key(r) === chosen) ?? desk.rows[0];
  const open = (r: Row) => {
    setChosen(key(r));
    setSaid(undefined);
    showPane();
  };
  const count = (g: Group) => desk.rows.filter((r) => r.group === g).length;

  return (
    <>
      <header>
        <p><strong>New arrival callback desk</strong> <span>{desk.store} store, {day(desk.now, { hour: "2-digit", minute: "2-digit" })}. Clients and stock are invented.</span></p>
        <button className="quiet" disabled={busy} onClick={() => { void act(api.resetSampleData).then(() => setChosen(undefined)); }}>Reset sample data</button>
      </header>
      <main>
        <h1>{headline(desk)}</h1>
        <p className="lead">For store associates: who to text about a new arrival, whose turn it is when there are too few, and what to say. {step(desk)}</p>
        <div className="columns">
          <section aria-label="Clients">
            {(Object.keys(titles) as Group[]).filter((g) => count(g) > 0).map((g) => (
              <div key={g} className={`group ${g}`}>
                <h2>{titles[g]} <span>{count(g)}</span></h2>
                {desk.rows.filter((r) => r.group === g).map((r) => (
                  <button key={key(r)} className="client" aria-current={row !== undefined && key(r) === key(row)} onClick={() => open(r)}>
                    <b>{r.client.name}</b><span>{piece(r.piece)}</span><small>{r.reason}</small>
                  </button>
                ))}
              </div>
            ))}
          </section>
          <section ref={pane} className="pane" aria-label="Chosen client">
            <Answer said={said} place="pane" />
            {row && <Client key={`${key(row)} ${row.group}`} row={row} desk={desk} busy={busy} act={act} said={said} forget={forget} />}
          </section>
        </div>
        <Shop desk={desk} busy={busy} act={act} said={said} />
      </main>
    </>
  );
}

/** The smallest sale that leaves fewer pieces than were promised. */
const toBreak = (p: Piece) => Math.max(1, p.here - p.promised + p.onTheWay + 1);

type Act = (work: () => Promise<Outcome>, place?: Place) => Promise<Outcome | undefined>;

function Client({ row, desk, busy, act, said, forget }: { row: Row; desk: Desk; busy: boolean; act: Act; said: Said | undefined; forget: () => void }) {
  const { client, piece: p, group, offerId } = row;
  const name = first(client.name);
  const writes = group === "NOW" || group === "UPDATE" || group === "BROKEN";
  return (
    <>
      <h2 className="who">{client.name}</h2>
      <p>{piece(p)}, {dollars(p.priceCents)}. {p.here} here, {p.promised} promised{p.onTheWay > 0 && `, ${p.onTheWay} on the way`}, {p.elsewhere} free at {desk.otherStore}. {name} has spent {dollars(client.spendCents)} this year.</p>
      <p className={`reason ${group}`}><b>{titles[group]}.</b> {row.reason}</p>
      {group === "BROKEN" && offerId !== null && (
        <div className="choice">
          <button disabled={busy || p.elsewhere === 0} onClick={() => void act(() => api.move({ offerId }))}>Move one from {desk.otherStore}</button>
          <span>{p.elsewhere ? `${desk.otherStore} has ${p.elsewhere} free. It takes two days.` : `${desk.otherStore} has none free, so an apology is what is left.`}</span>
        </div>
      )}
      {writes && <Writer row={row} desk={desk} busy={busy} act={act} said={said} forget={forget} />}
      {!writes && row.lastText && <><p className="label">Last text to {name}</p><p className="bubble">{row.lastText}</p></>}
      {group === "HELD" && offerId !== null && (
        <>
          <p className="label">What happens next? Choose one.</p>
          <div className="choice">
            {!row.arrives && <button disabled={busy} onClick={() => void act(() => api.reportStock({ sourceId: reportId(), sku: p.sku, change: -toBreak(p) }))}>{toBreak(p) === 1 ? "The till sells it by mistake" : `The till sells ${toBreak(p)} by mistake`}</button>}
            {row.reason.startsWith("Texted") && <button className="quiet" disabled={busy} onClick={() => void act(() => api.reply({ offerId, answer: "YES" }))}>{name} says yes</button>}
            {!row.arrives && <button className="quiet" disabled={busy} onClick={() => void act(() => api.reply({ offerId, answer: "BOUGHT" }))}>{name} buys it</button>}
            <button className="quiet" disabled={busy} onClick={() => void act(() => api.reply({ offerId, answer: "NO" }))}>{name} says no</button>
            <button className="quiet" disabled={busy} onClick={() => void act(() => api.reply({ offerId, answer: "STOP" }))}>{name} replies STOP</button>
          </div>
        </>
      )}
    </>
  );
}

function Writer({ row, desk, busy, act, said, forget }: { row: Row; desk: Desk; busy: boolean; act: Act; said: Said | undefined; forget: () => void }) {
  const { client, piece: p, group } = row;
  const [draft, setDraft] = useState<Draft>();
  const [text, setText] = useState("");
  const [flags, setFlags] = useState<Flag[]>([]);
  const [writing, setWriting] = useState(false);
  const latest = useRef(0);

  const write = useCallback(async (useAi: boolean) => {
    const turn = ++latest.current;
    setWriting(true);
    try {
      const d = await api.loadDraft(client.id, p.sku, useAi);
      if (turn === latest.current) { setDraft(d); setText(d.text); setFlags([]); }
    } catch (e) {
      if (turn === latest.current) setDraft({ text: "", writer: "No text yet", note: (e as Error).message });
    } finally {
      if (turn === latest.current) setWriting(false);
    }
  }, [client.id, p.sku]);
  useEffect(() => { void write(false); return () => { latest.current++; }; }, [write]);

  // Checked by the server a moment after typing stops, with the same code that decides when Send is pressed.
  useEffect(() => {
    if (!draft || text === draft.text) { setFlags([]); return; }
    let old = false; // a slow answer about earlier words must not mark the words of now
    const timer = setTimeout(() => { api.checkText(client.id, p.sku, text).then((f) => { if (!old) setFlags(f); }).catch(() => undefined); }, 350);
    return () => { old = true; clearTimeout(timer); };
  }, [text, draft, client.id, p.sku]);

  const edited = draft !== undefined && text !== draft.text;
  return (
    <>
      <label className="label" htmlFor="text">Text to {first(client.name)}</label>
      <textarea id="text" rows={5} value={text} onChange={(e) => { setText(e.target.value); forget(); }} />
      <p className="writer"><b>{writing ? "Writing..." : edited ? "Changed by you" : draft?.writer}.</b> {writing ? "" : edited ? "Prices, sizes, days, stock counts and offers are checked as you type." : draft?.note}</p>
      {flags.length > 0 && !(said?.place === "pane" && said.flags.length) && <ul className="flags">{flags.map((f) => <li key={f.quote + f.problem}>{f.quote && <q>{f.quote}</q>} {f.problem}</li>)}</ul>}
      <div className="choice">
        <button disabled={busy || writing} onClick={() => void act(() => api.send({ clientId: client.id, sku: p.sku, text }))}>
          {group === "NOW" ? "Send and hold the piece" : group === "UPDATE" ? "Send the new day" : "Send the apology"}
        </button>
        <button className="quiet" disabled={busy || writing} onClick={() => { forget(); void write(true); }}>Write with AI</button>
        {edited && <button className="quiet" disabled={busy || writing} onClick={() => { forget(); void write(false); }}>Back to house wording</button>}
      </div>
      {!desk.ai && <p className="writer">No AI model is connected right now. "Write with AI" gives the house wording and says so.</p>}
    </>
  );
}

function Shop({ desk, busy, act, said }: { desk: Desk; busy: boolean; act: Act; said: Said | undefined }) {
  const [form, setForm] = useState({ name: "", sku: desk.pieces[0]?.sku ?? "", askedOn: desk.now.slice(0, 10), textsOk: true, spend: "0" });
  const set = (change: Partial<typeof form>) => setForm({ ...form, ...change });
  return (
    <>
      <section>
        <h2>Whose turn comes first</h2>
        <div className="choice">
          {([["ASKED_FIRST", "Who asked first"], ["BUYS_MOST", "Who buys most"]] as const).map(([order, label]) => (
            <label key={order} className="pick"><input type="radio" name="order" checked={desk.order === order} disabled={busy} onChange={() => void act(() => api.setOrder({ order }), "turns")} /> {label}</label>
          ))}
          <button className="quiet" disabled={busy} onClick={() => void act(api.nextDay, "turns")}>Jump to closing time tomorrow</button>
        </div>
        <Answer said={said} place="turns" />
        <p>Clients who asked come before clients who only bought something like it. A hold ends at closing time on the next day.</p>
      </section>
      <section>
        <h2>Stock in the store</h2>
        <Answer said={said} place="stock" />
        <div>
          <table>
            <thead><tr><th>Piece</th><th>Here</th><th>Promised</th><th>{desk.otherStore}</th><th>Report</th></tr></thead>
            <tbody>
              {desk.pieces.map((p) => (
                <tr key={p.sku} className={p.promised - p.onTheWay > p.here ? "short" : ""}>
                  <td>{piece(p)}</td><td data-label="Here">{p.here}</td><td data-label="Promised">{p.promised}{p.onTheWay > 0 && `, ${p.onTheWay} on the way`}</td><td data-label={desk.otherStore}>{p.elsewhere}</td>
                  <td className="buttons">
                    <button className="quiet" aria-label={`Sell one ${piece(p)}`} disabled={busy || p.here === 0} onClick={() => void act(() => api.reportStock({ sourceId: reportId(), sku: p.sku, change: -1 }), "stock")}>Sell 1</button>
                    <button className="quiet" aria-label={`Deliver one ${piece(p)}`} disabled={busy} onClick={() => void act(() => api.reportStock({ sourceId: reportId(), sku: p.sku, change: 1 }), "stock")}>Deliver 1</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>Add a client who asked for a piece</h2>
        <form className="choice" onSubmit={(e) => { e.preventDefault(); void act(() => api.addRequest({ ...form, spend: form.spend.trim() === "" ? 0 : Number(form.spend) }), "form").then((o) => { if (o?.ok) setForm((f) => ({ ...f, name: "" })); }); }}>
          <label>Client<input value={form.name} maxLength={60} required onChange={(e) => set({ name: e.target.value })} /></label>
          <label>Piece<select value={form.sku} onChange={(e) => set({ sku: e.target.value })}>{desk.pieces.map((p) => <option key={p.sku} value={p.sku}>{piece(p)}</option>)}</select></label>
          <label>Asked on<input type="date" value={form.askedOn} required onChange={(e) => set({ askedOn: e.target.value })} /></label>
          <label>Spent this year, $<input type="number" min={0} max={1000000} step="any" value={form.spend} onChange={(e) => set({ spend: e.target.value })} /></label>
          <label className="pick"><input type="checkbox" checked={form.textsOk} onChange={(e) => set({ textsOk: e.target.checked })} /> Agreed to texts</label>
          <button disabled={busy}>Add to the line</button>
        </form>
        <Answer said={said} place="form" />
        <p>Please use an invented name. Other visitors do not see your desk.</p>
      </section>
      <section>
        <h2>What happened</h2>
        <p>{people(desk.result.offers, "client was", "clients were")} offered a piece by text. {desk.result.bought} bought it{desk.result.bought > 0 && `, for ${dollars(desk.result.boughtCents)}`}.</p>
        {desk.log.length ? <ol className="log">{desk.log.map((l, i) => <li key={desk.log.length - i}>{l}</li>)}</ol> : null}
      </section>
    </>
  );
}
