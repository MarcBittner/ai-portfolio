import { useEffect, useRef, useState } from "react";
import { api, look, query } from "./api";
import type { Notice, Run } from "./App";
import { Move } from "./Offers";
import type { Deal, Desk, Offer, Sheet } from "./types";
import { cited, costLine, money } from "./view";

const USE = { Used: "Used", Beaten: "Not used", NeedsProof: "Fine print", DoesNotApply: "Does not apply" };
const DEALS = ["Price", "Finance", "Lease"] as const;

export function Detail({ desk, at, close, run, working, notice }: {
  desk: Desk; at: { dealer: string; stock: string }; close: () => void; run: Run; working: boolean; notice: Notice;
}) {
  const [offer, setOffer] = useState<Offer | null>(null);
  const [failed, setFailed] = useState("");
  const [tab, setTab] = useState<Deal["deal"] | null>(null);
  const [page, setPage] = useState<{ sheet: Sheet | null; version: number } | string | null>(null);
  const [reason, setReason] = useState("");
  const box = useRef<HTMLDialogElement>(null);
  const row = desk.rows.find((r) => r.dealer === at.dealer && r.stock === at.stock);
  const dealer = desk.dealers.find((d) => d.id === at.dealer)!;

  useEffect(() => { box.current?.showModal(); }, []);
  useEffect(() => {
    let current = true;
    look<Offer>("GET", "/offer" + query(at)).then((o) => { if (current) { setOffer(o); setFailed(""); } }, (e) => { if (current) setFailed(e.message); });
    setPage(null);
    return () => { current = false; };
  }, [at.dealer, at.stock, desk]);

  const base = { ...at, version: desk.version };
  const differs = DEALS.find((d) => { const k = d.toLowerCase() as "price"; return row && (row.live?.[k] ?? null) !== (row.next?.[k] ?? null); });
  const chosen = tab ?? differs ?? "Price";
  const deal = offer?.deals.find((d) => d.deal === chosen);
  const terms = offer?.next?.[(chosen.toLowerCase() + "Terms") as "priceTerms"];
  const was = offer?.live?.[(chosen.toLowerCase() + "Terms") as "priceTerms"];
  const basis = cited(was);
  const others = deal?.programs.filter((p) => p.use === "DoesNotApply" && !basis.includes(p.id)) ?? [];

  return (
    <dialog ref={box} onClose={close} onClick={(e) => e.target === box.current && box.current?.close()} aria-label="Offer detail">
      <div className="sticker">
        <div className="top">
          <div>
            <h2>{row ? `${row.year} ${row.model} ${row.trim}` : "Vehicle"}</h2>
            <p>{dealer.name}, stock {at.stock}{offer && <>, VIN <span className="mono">{offer.vehicle.vin || "missing"}</span></>}</p>
          </div>
          <button className="quiet" onClick={() => box.current?.close()}>Close</button>
        </div>
        {notice && <p className={`notice ${notice.tone}`} role="status">{notice.text}</p>}
        {failed && <p className="notice bad">{failed}</p>}
        {!row && !failed && offer && <p>This vehicle is no longer listed and is off the site.</p>}

        {row && (
          <div className="scroll"><table className="compare">
            <thead><tr><th></th><th>Struck out: on the site now. Bold: what today's bulletin gives.</th></tr></thead>
            <tbody>{DEALS.map((d) => <tr key={d}><th>{d}{d !== "Price" && " / mo"}</th><td><Move live={row.live} next={row.next} name={d.toLowerCase() as "price"} gone={row.state === "Gone"} /></td></tr>)}</tbody>
          </table></div>
        )}
        {row && row.state !== "Held" && row.reason && <p className="reason">{row.reason}</p>}
        {row && row.loss > 0 && <p className="reason">What it could cost the dealer: {costLine(row, desk)}</p>}

        {row?.state === "Held" && (
          <section className="hold">
            <h3>On hold</h3>
            <ul>{row.holds.map((h) => <li key={h.code + h.why}>{h.why}</li>)}</ul>
            {row.live && row.live.price === null && <p>The site says "Call for price" until this is settled.</p>}
            {row.takeDown && <p>The live number is too low while you decide. Publishing switches it to "Call for price".</p>}
            {row.holds.some((h) => h.code === "TwoDealers") && (
              <button disabled={working} onClick={() => run(async () => { await api("POST", "/keep", base); return `The vehicle stays at ${dealer.name}. The other listing comes off with the next publish.`; })}>The vehicle is at {dealer.name}</button>
            )}
            {row.holds.every((h) => h.canApprove) ? (
              <form onSubmit={(e) => { e.preventDefault(); run(async () => { await api("POST", "/approve", { ...base, reason }); setReason(""); return "Approved for exactly these numbers. If they change, it goes back on hold."; }); }}>
                <label>Reason for running it anyway<input value={reason} minLength={5} maxLength={200} required onChange={(e) => setReason(e.target.value)} /></label>
                <button disabled={working}>Approve these numbers</button>
              </form>
            ) : <p className="hint">This cannot be approved, only corrected.</p>}
          </section>
        )}
        {offer?.approval && <p className="reason">Approved: {offer.approval}</p>}

        {offer && offer.deals.length > 0 && (
          <section>
            <h3>How today's number is worked out</h3>
            <div className="seg" role="group" aria-label="Deal type">{DEALS.map((d) => <button key={d} aria-pressed={d === chosen} onClick={() => setTab(d)}>{d}</button>)}</div>
            {deal && <>
              <ul className="programs">
                {deal.programs.filter((p) => !others.includes(p)).map((p) => (
                  <li key={p.id} className={p.use}><span className="tag">{p.use !== "Used" && basis.includes(p.id) ? "Was used" : USE[p.use]}</span><span><b>{p.id}</b> {p.what}<small>{p.why}</small></span></li>
                ))}
              </ul>
              {deal.amount === null ? <p>No lease program covers this vehicle, so no lease payment may be shown.</p> : (
                <table className="math"><tbody>{deal.math.map((m, i) => <tr key={i}><td>{m.label}</td><td className="n">{m.amount}</td></tr>)}</tbody></table>
              )}
              {was && was !== terms && <><h4>What the site says now</h4><p className="print">{was}</p></>}
              {terms && <><h4>Fine print that goes with today's number</h4><p className="print">{terms}</p></>}
              {others.length > 0 && <details><summary>{others.length} programs that do not apply</summary><ul className="programs">{others.map((p) => <li key={p.id}><span><b>{p.id}</b> {p.what}<small>{p.why}</small></span></li>)}</ul></details>}
            </>}
          </section>
        )}

        <section>
          <h3>What the dealer site serves</h3>
          <button className="quiet" onClick={() => look<{ sheet: Sheet | null; version: number }>("GET", "/site" + query(at)).then(setPage, (e) => setPage(e.message as string))}>Look at the live page</button>
          {typeof page === "string" ? <p className="reason">{page}</p> : page && (
            <p className="reason">{page.sheet === null ? "The vehicle is not on the site." : page.sheet.price === null ? "The site says \"Call for price\"."
              : `The site shows ${money(page.sheet.price)}, finance ${money(page.sheet.finance)}${page.sheet.lease ? `, lease ${money(page.sheet.lease)}` : ", no lease"}.`} Written by publish {page.version}.</p>
          )}
        </section>

        {offer && !offer.vehicle.gone && <Correct key={offer.vehicle.vin + offer.vehicle.msrp + offer.vehicle.price} offer={offer} working={working}
          save={(v) => run(async () => { await api("PUT", "/vehicle", { ...base, ...v }); return "The feed row was corrected and the offer worked out again."; })} />}
      </div>
    </dialog>
  );
}

function Correct({ offer, working, save }: { offer: Offer; working: boolean; save: (v: { vin: string; msrp: number; price: number }) => void }) {
  const [vin, setVin] = useState(offer.vehicle.vin);
  const [msrp, setMsrp] = useState(String(offer.vehicle.msrp || ""));
  const [price, setPrice] = useState(String(offer.vehicle.price || ""));
  return (
    <section>
      <h3>Correct the feed row</h3>
      <form className="correct" onSubmit={(e) => { e.preventDefault(); save({ vin, msrp: Number(msrp), price: Number(price) }); }}>
        <label>VIN<input className="mono" value={vin} required maxLength={20} onChange={(e) => setVin(e.target.value)} /></label>
        <label>MSRP $<input type="number" min="1" max="1000000" step="0.01" required value={msrp} onChange={(e) => setMsrp(e.target.value)} /></label>
        <label>Dealer price $<input type="number" min="1" max="1000000" step="0.01" required value={price} onChange={(e) => setPrice(e.target.value)} /></label>
        <button className="quiet" disabled={working}>Save and work it out again</button>
      </form>
    </section>
  );
}
