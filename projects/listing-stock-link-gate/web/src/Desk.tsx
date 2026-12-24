import { useMemo, useRef, useState } from "react";
import { check, fromBarcode, fromTitle, units, type Listing, type Recipe } from "./checks";
import { current, link, onStock, parsePaste, sameRecipe, sellable, stock, undo, type Entry } from "./ledger";
import { decide, type Rule } from "./rule";
import { SKUS } from "./sample";
import { LABEL, says } from "./spec";

const NAMES = Object.fromEntries(SKUS.map((s) => [s.id, s.name]));
const TITLES: Record<string, string> = { weight: "Weight", count: "Pack count", variant: "Variant", price: "Price per unit" };
const STATES = { agrees: "Agrees", against: "Against", silent: "No answer" };

type Props = { rule: Rule; listings: Listing[]; log: Entry[]; onLog: (change: (log: Entry[]) => Entry[]) => void; onPaste: (rows: Listing[]) => string | undefined };

export function Desk({ rule, listings, log, onLog, onPaste }: Props) {
  const [open, setOpen] = useState(listings[0].id);
  const listing = listings.find((l) => l.id === open) ?? listings[0];
  const onHand = useMemo(() => stock(SKUS, log), [log]);
  const detail = useRef<HTMLDivElement>(null);
  const pick = (id: string) => {
    setOpen(id);
    if (matchMedia("(max-width: 860px)").matches) requestAnimationFrame(() => detail.current?.scrollIntoView({ block: "start" }));
  };

  const state = (l: Listing) => {
    const now = current(log, l.id);
    if (now) return { tone: "go", text: "Linked by a person" };
    const d = decide(l, SKUS, rule);
    return d.alone ? { tone: "", text: "The rule would link it" } : { tone: "hold", text: `Person: ${d.because.map((b) => LABEL[b]).join(", ")}` };
  };
  const waiting = listings.filter((l) => state(l).tone === "hold").length;

  return <section className="panel" aria-labelledby="h-desk">
    <h2 id="h-desk">New listings under this rule</h2>
    <p>Where the barcode is known, these are already live on the barcode alone. With the rule above, {waiting} of {listings.length} would need a person. Open one to see what a sale takes from the shelf.</p>
    <div className="desk">
      <div>
        <ul className="list">{listings.map((l) => {
          const s = state(l);
          return <li key={l.id}><button aria-pressed={l.id === listing.id} onClick={() => pick(l.id)}>
            <b>{l.title}</b><small className={s.tone}>{s.text}</small></button></li>;
        })}</ul>
        <Paste onPaste={(rows) => { const id = onPaste(rows); if (id) setOpen(id); }} />
      </div>
      <div ref={detail}><Detail key={listing.id} listing={listing} log={log} onHand={onHand} onLog={onLog} /></div>
    </div>
    {log.length > 0 && <>
      <h3>Stock entries</h3>
      <div className="scroll"><table>
        <thead><tr><th>Listing</th><th>Entry</th><th>Units taken off the count</th><th>Reason</th></tr></thead>
        <tbody>{log.map((e, i) => <tr key={i}><td>{e.title}</td><td>{e.kind === "link" ? `Linked to ${says(e.recipe, SKUS)}` : "Link taken back"}</td>
          <td>{Object.entries(e.delta).map(([id, n]) => `${NAMES[id]} ${n > 0 ? n : `+${-n} back`}`).join(", ") || "none"}</td><td>{e.note || "none given"}</td></tr>)}</tbody>
      </table></div>
    </>}
  </section>;
}

type Row = { sku: string; units: string };
const toRows = (r: Recipe): Row[] => Object.entries(r).map(([sku, n]) => ({ sku, units: String(n) }));

function Detail({ listing: l, log, onHand, onLog }: { listing: Listing; log: Entry[]; onHand: Record<string, number>; onLog: Props["onLog"] }) {
  const now = current(log, l.id), barcode = fromBarcode(l, SKUS), title = fromTitle(l, SKUS);
  const [rows, setRows] = useState<Row[]>(() => toRows(now?.recipe ?? barcode ?? title ?? {}));
  const [from, setFrom] = useState(now ? "The current link." : barcode ? "Read from the barcode." : title ? "Read from the title by rules." : "Nothing could be read. Add the items by hand.");
  const edits = useRef(0);
  const [asking, setAsking] = useState(false), [note, setNote] = useState("");

  const bad = rows.some((r) => !/^\d{1,3}$/.test(r.units) || Number(r.units) < 1) || new Set(rows.map((r) => r.sku)).size !== rows.length;
  const recipe: Recipe = bad ? {} : Object.fromEntries(rows.map((r) => [r.sku, Number(r.units)]));
  const ready = units(recipe) > 0;
  const checks = ready ? check(l, recipe, SKUS) : [], against = checks.filter((c) => c.state === "against");
  const done = Boolean(now && ready && sameRecipe(now.recipe, recipe));
  const before = now?.recipe ?? l.linked;
  const after = ready ? stock(SKUS, link(log, l, recipe, "")) : onHand;
  const touched = [...new Set([...Object.keys(recipe), ...Object.keys(before ?? {})])];

  const put = (next: Row[], text: string) => { edits.current++; setRows(next); setFrom(text); };
  const take = (r: Recipe, text: string) => put(toRows(r), text);
  const change = (i: number, part: Partial<Row>) => put(rows.map((r, j) => (i === j ? { ...r, ...part } : r)), "Changed by hand.");

  const ask = async () => {
    const asked = edits.current;
    setAsking(true);
    let reason = "The server did not answer.";
    try {
      const res = await fetch("/api/propose", { method: "POST", headers: { "Content-Type": "application/json" }, signal: AbortSignal.timeout(25000),
        body: JSON.stringify({ title: l.title, grams: l.grams, skus: SKUS.map(({ id, name, grams }) => ({ id, name, grams })) }) });
      const got = await res.json();
      if (edits.current !== asked) {
        setFrom("You changed the link while the AI was asked, so your link stays.");
        setAsking(false);
        return;
      }
      if (got.link) {
        take(got.link, `Proposed by ${got.source}. The checks below are code.`);
        setAsking(false);
        return;
      }
      reason = got.reason ?? got.error ?? reason;
    } catch { /* the rules below take over */ }
    if (edits.current !== asked) setFrom(`${reason} Your link stays.`);
    else if (title) take(title, `${reason} Read from the title and weight by rules instead.`);
    else setFrom(`${reason} The rules cannot read this title either. Add the items by hand.`);
    setAsking(false);
  };

  return <div className="detail">
    <h3>{l.title}</h3>
    <p className="muted">{l.channel}. Barcode {l.barcode || "empty"}. {l.grams == null ? "No weight" : `${l.grams} g`}. {l.price == null ? "No price" : `$${l.price.toFixed(2)}`}. {l.sold} sold.</p>

    <h4>One sale takes from the shelf</h4>
    <div className="buttons">
      <button disabled={!barcode} onClick={() => take(barcode!, "Read from the barcode.")}>Read barcode</button>
      <button disabled={!title} onClick={() => take(title!, "Read from the title by rules.")}>Read title</button>
      <button disabled={asking} onClick={ask}>{asking ? "Asking" : "Ask AI"}</button>
    </div>
    <p className="from" role="status">{from}</p>
    {rows.map((r, i) => <div className="line" key={i}>
      <input aria-label="Units" inputMode="numeric" value={r.units} onChange={(e) => change(i, { units: e.target.value.trim() })} />
      <select aria-label="Item" value={r.sku} onChange={(e) => change(i, { sku: e.target.value })}>{SKUS.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
      <button className="quiet" onClick={() => put(rows.filter((_, j) => j !== i), "Changed by hand.")}>Remove</button>
    </div>)}
    {rows.length < 6 && <button className="quiet" onClick={() => put([...rows, { sku: SKUS.find((s) => !rows.some((r) => r.sku === s.id))!.id, units: "1" }], "Changed by hand.")}>Add item</button>}
    {bad && <p className="error" role="alert">Give each item once, with 1 to 999 units.</p>}

    {ready && <>
      <h4>What the listing says about it</h4>
      <ul className="says">{checks.map((c) => <li key={c.name} className={c.state}><b>{STATES[c.state]}</b><span><b>{TITLES[c.name]}.</b> {c.says}</span></li>)}</ul>

      <h4>What it does to stock</h4>
      <p role="status">{onStock(log, l, recipe, SKUS)}</p>
      <div className="scroll"><table>
        <thead><tr><th>Item</th><th>Count now</th><th>With this link</th></tr></thead>
        <tbody>{touched.map((id) => <tr key={id}><td>{NAMES[id]}</td><td>{onHand[id].toLocaleString("en-US")}</td><td className={after[id] < 0 ? "bad" : ""}>{after[id].toLocaleString("en-US")}{after[id] < 0 && ", count the shelf first"}</td></tr>)}
          <tr><td>This listing can sell</td><td>{before ? sellable(before, onHand).toLocaleString("en-US") : "not linked"}</td><td>{sellable(recipe, after).toLocaleString("en-US")}</td></tr></tbody>
      </table></div>
      {against.length > 0 && !done && <label className="why">{against.length} {against.length === 1 ? "check is" : "checks are"} against this link. Say why it is right anyway:
        <input value={note} maxLength={120} onChange={(e) => setNote(e.target.value)} /></label>}
    </>}
    <div className="buttons">
      <button className="main" disabled={!ready || done || (against.length > 0 && !note.trim())} onClick={() => { edits.current++; onLog((old) => link(old, l, recipe, against.length ? note.trim() : "")); }}>Link and correct stock</button>
      {now && <button onClick={() => { edits.current++; onLog((old) => undo(old, l.id)); setFrom("Link taken back. The count is as it was before."); }}>Undo link</button>}
    </div>
  </div>;
}

function Paste({ onPaste }: { onPaste: (rows: Listing[]) => void }) {
  const [text, setText] = useState(""), [errors, setErrors] = useState<string[]>([]), [added, setAdded] = useState(0), [tried, setTried] = useState(false);
  return <details>
    <summary>Paste your own listings</summary>
    <p>Comma or tab separated. The first line names the columns: title, barcode, grams, price, sold. Only title is required.</p>
    <p className="muted">Barcodes in the sample catalog: {SKUS[0].barcode} is one {SKUS[0].name}, {SKUS[0].caseBarcode} is a case of {SKUS[0].caseQty}.</p>
    <textarea aria-label="Listings to paste" rows={5} value={text} onChange={(e) => setText(e.target.value)} placeholder={`title,barcode,grams,price\n"Oat Bar Chocolate, 6 Pack",${SKUS[0].barcode},290,14`} />
    <button onClick={() => {
      const { rows, errors } = parsePaste(text);
      setErrors(errors);
      setTried(true);
      setAdded(errors.length ? 0 : rows.length);
      if (!errors.length && rows.length) { onPaste(rows); setText(""); }
    }}>Add listings</button>
    {added > 0 && <p role="status">{added} added at the top of the list.</p>}
    {!errors.length && added === 0 && tried && <p className="error" role="alert">There is no listing under the first line.</p>}
    {errors.length > 0 && <p role="status">Nothing was added yet. Correct this and press Add listings again:</p>}
    {errors.slice(0, 5).map((e) => <p className="error" role="alert" key={e}>{e}</p>)}
    {errors.length > 5 && <p className="error">And {errors.length - 5} more {errors.length === 6 ? "line" : "lines"} with mistakes.</p>}
  </details>;
}
