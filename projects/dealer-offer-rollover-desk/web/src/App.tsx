import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, hasDesk, openDesk } from "./api";
import { BulletinTab } from "./BulletinTab";
import { Detail } from "./Detail";
import { FeedTab } from "./FeedTab";
import { Offers } from "./Offers";
import type { Desk } from "./types";
import { busy, count, headline, place, placeOf, publishable, siteDown, TABS, unconfirmed, type At, type Tab } from "./view";

export type Notice = { tone: "good" | "bad"; text: string } | null;
export type Run = (work: () => Promise<string | void>) => Promise<boolean>;

let opening: Promise<void> | null = null;

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [{ tab, open }, setPlace] = useState(() => placeOf(location.hash));
  const openedHere = useRef(false);
  const [dealer, setDealer] = useState("");
  const [takeDown, setTakeDown] = useState(true);
  const [notice, setNotice] = useState<Notice>(null);
  const [working, setWorking] = useState(false);
  const newest = useRef(0);

  useEffect(() => {
    const moved = () => { const p = placeOf(location.hash); if (!p.open) openedHere.current = false; setPlace(p); };
    window.addEventListener("hashchange", moved);
    return () => window.removeEventListener("hashchange", moved);
  }, []);
  const setTab = useCallback((t: Tab) => { location.hash = place(t); }, []);
  const close = useCallback(() => { if (openedHere.current) history.back(); else location.hash = place("Offers"); }, []);

  const load = useCallback(async () => {
    const mine = ++newest.current;
    try {
      if (!hasDesk()) await (opening ??= openDesk().finally(() => (opening = null)));
      const d = await api<Desk>("GET");
      if (mine === newest.current) setDesk(d);
    } catch (e) {
      if (e instanceof ApiError && e.code === "no_desk") {
        await (opening ??= openDesk().finally(() => (opening = null)));
        const d = await api<Desk>("GET");
        // Only an open vehicle is left; text being typed on another tab stays.
        if (placeOf(location.hash).open) setTab("Offers");
        setDesk(d);
        setNotice({ tone: "bad", text: "Your earlier desk has expired, so a new one with the sample data is open." });
      } else throw e;
    }
  }, [setTab]);

  const run: Run = useCallback(async (work) => {
    setWorking(true);
    setNotice(null);
    try {
      const text = await work();
      await load();
      if (text) setNotice({ tone: "good", text });
      return true;
    } catch (e) {
      await load().catch(() => {});
      setNotice({ tone: "bad", text: e instanceof Error ? e.message : "Something went wrong. Nothing was changed." });
      return false;
    } finally {
      setWorking(false);
    }
  }, [load]);

  useEffect(() => {
    const go = () => load().catch((e) => setNotice({ tone: "bad", text: e.message }));
    go();
    const back = () => document.visibilityState === "visible" && go();
    document.addEventListener("visibilitychange", back);
    window.addEventListener("desk-gone", go);
    return () => { document.removeEventListener("visibilitychange", back); window.removeEventListener("desk-gone", go); };
  }, [load]);

  const sending = desk ? busy(desk) : false;
  useEffect(() => {
    if (!sending) return;
    const t = setInterval(() => load().catch(() => {}), 600);
    return () => clearInterval(t);
  }, [sending, load]);

  if (!desk) return <main className="wait">{notice ? <><p>{notice.text}</p><button onClick={() => run(async () => {})}>Try again</button></> : "Comparing the dealer sites with today's bulletin..."}</main>;

  const top = headline(desk);
  const send = publishable(desk, takeDown, "");
  const down = desk.rows.filter((r) => r.takeDown && !r.job).length;
  const stuck = desk.dealers.filter((d) => unconfirmed(desk).has(d.id));
  const refused = desk.dealers.filter((d) => siteDown(d) && !stuck.includes(d) && !sending);
  const publish = (only: string) => run(async () => {
    const r = await api<{ offers: number; takenDown: number; removed: number; dealers: string[]; skipped: string[] }>("POST", "/publish", { version: desk.version, takeDown, dealer: only || null });
    return `Sent to ${count(r.dealers.length, "dealer site")}: ${count(r.offers, "new offer")}, ${r.takenDown} taken down, ${r.removed} removed.` +
      (r.skipped.length ? ` Skipped ${r.skipped.join(", ")} until its site is read back.` : "");
  });
  const finish = (id: string) => run(async () => {
    const r = await api<{ alreadyLive: number; sentAgain: number; dropped: number }>("POST", `/dealers/${id}/finish`, {});
    return `The site already had ${r.alreadyLive}, so they were not sent again. ${r.sentAgain} never arrived and went out now.` +
      (r.dropped ? ` ${r.dropped} were dropped because the numbers changed in the meantime. Publish again for those.` : "");
  });
  const show = (r: At) => { setNotice(null); openedHere.current = true; location.hash = place("Offers", r); };

  return (
    <>
      <header>
        <div>
          <strong>Dealer offer rollover desk</strong>
          <span>Averic factory incentives, bulletin revision {desk.revision}</span>
        </div>
        <DateField key={desk.adDate} date={desk.adDate} working={working} use={(date) => run(async () => { await api("PUT", "/date", { date, version: desk.version }); return "Every offer was worked out again for this date."; })} />
        <button className="quiet" disabled={working} onClick={() => run(async () => { await api("POST", "/reset", {}); setDealer(""); setTab("Offers"); return "The sample data is back."; })}>Reset sample data</button>
      </header>

      <section className={`answer ${top.tone}`}>
        <div>
          <p className="what">The factory changed its incentives. For the team that runs the dealers' websites: which advertised prices and payments are wrong now, which new ones look like a mistake, and one button to update the rest.</p>
          <h1>{top.title}</h1>
          {top.text && <p>{top.text}</p>}
        </div>
        <div className="go">
          <button className="main" disabled={working || sending || send.length === 0} onClick={() => publish("")}>
            {sending ? "Sending to the dealer sites..." : send.length ? `Publish ${count(send.length, "cleared update")}` : "Nothing cleared to publish"}
          </button>
          {down > 0 && <label className="check"><input type="checkbox" checked={takeDown} onChange={(e) => setTakeDown(e.target.checked)} />
            Also switch {count(down, "held offer")} that {down === 1 ? "is" : "are"} too low now to "Call for price"</label>}
        </div>
      </section>

      {notice && <p className={`notice ${notice.tone}`} role="status"><span>{notice.text}</span><button className="x" aria-label="Close message" onClick={() => setNotice(null)}>×</button></p>}
      {stuck.map((d) => (
        <p className="notice stuck" key={d.id}>
          <span><b>{d.name}</b> {d.lastResult ? d.lastResult[0].toLowerCase() + d.lastResult.slice(1) : "did not confirm its last delivery."}</span>
          <button disabled={working} onClick={() => finish(d.id)}>Read the site back and finish</button>
        </p>
      ))}
      {refused.map((d) => (
        <p className="notice stuck" key={d.id}>
          <span><b>{d.name}</b> {d.lastResult[0].toLowerCase() + d.lastResult.slice(1)}</span>
          <button disabled={working || publishable(desk, takeDown, d.id).length === 0} onClick={() => publish(d.id)}>Send to this dealer again</button>
        </p>
      ))}
      {desk.newRevision && tab !== "Factory bulletin" && (
        <p className="notice news"><span>The factory sent a <b>correction</b> to program 26-130.</span><button className="quiet" onClick={() => setTab("Factory bulletin")}>Open the bulletin</button></p>
      )}

      <nav aria-label="Sections">{TABS.map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{t}</button>)}</nav>
      <main>
        {tab === "Offers" && <Offers desk={desk} dealer={dealer} setDealer={setDealer} takeDown={takeDown} working={working || sending} publish={publish} show={show} run={run} />}
        {tab === "Factory bulletin" && <BulletinTab desk={desk} run={run} working={working} done={() => setTab("Offers")} />}
        {tab === "Dealer feeds" && <FeedTab desk={desk} start={dealer} run={run} working={working} done={(id) => { setDealer(id); setTab("Offers"); }} />}
        {tab === "History" && (
          <ol className="history">{desk.events.map((e, i) => <li key={i}><time>{new Date(e.at).toLocaleTimeString("en-US")}</time>{e.text}</li>)}</ol>
        )}
      </main>
      <footer>The brand, dealers, vehicles and programs are invented. The dealer sites are simulated. Payments leave out taxes and dealer fees.</footer>
      {open && desk.dealers.some((d) => d.id === open.dealer) && <Detail key={place("Offers", open)} desk={desk} at={open} close={close} run={run} working={working} notice={notice} />}
    </>
  );
}

function DateField({ date, working, use }: { date: string; working: boolean; use: (date: string) => void }) {
  const [value, setValue] = useState(date);
  return (
    <form className="date" onSubmit={(e) => { e.preventDefault(); use(value); }}>
      <label>Advertising date<input type="date" required min="2020-01-01" max="2040-12-31" value={value} onChange={(e) => setValue(e.target.value)} /></label>
      {value !== date && <button disabled={working}>Use this date</button>}
    </form>
  );
}
