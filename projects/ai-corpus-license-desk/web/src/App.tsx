import { useEffect, useMemo, useState } from "react";
import type { Offer } from "./data";
import { DealPage } from "./DealPage";
import { LedgerPage } from "./LedgerPage";
import { ReaderPage } from "./ReaderPage";
import { RulesPage } from "./RulesPage";
import { load, sample, save, worthOf, type Desk } from "./state";

const TABS = [["offers", "Offers"], ["letter", "Read a letter"], ["ledger", "Rights ledger"], ["rules", "House rules"]] as const;
type Tab = (typeof TABS)[number][0];
const here = (): Tab => TABS.find(([id]) => `#${id}` === location.hash)?.[0] ?? "offers";

const store = (): Pick<Storage, "getItem" | "setItem" | "removeItem"> => {
  try {
    return window.localStorage;
  } catch {
    return { getItem: () => null, setItem: () => {}, removeItem: () => {} };
  }
};

export function App() {
  const [tab, setTab] = useState<Tab>(here);
  const [desk, setDesk] = useState<Desk>(() => load(store()));
  const [round, setRound] = useState(0);
  const worth = useMemo(() => worthOf(desk), [desk.offers, desk.lots, desk.rules]);
  useEffect(() => save(desk, store()), [desk]);
  useEffect(() => {
    const go = () => { setTab(here()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);
  const change = (part: Partial<Desk>) => setDesk((d) => ({ ...d, ...part }));
  const reset = () => {
    setDesk(sample());
    setRound((n) => n + 1);
    location.hash = "offers";
    window.scrollTo(0, 0);
  };
  const addOffer = (offer: Offer) => {
    change({ offers: [offer, ...desk.offers.filter((o) => o.id !== offer.id)].slice(0, 12), selected: offer.id });
    location.hash = "offers";
  };
  return (
    <>
      <header>
        <div>
          <h1>AI license desk</h1>
          <p>An AI company wants to license your journals. See what you may grant, what the offer is really worth, and what to send back.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <nav aria-label="Pages">{TABS.map(([id, name]) => <a key={id} href={`#${id}`} aria-current={tab === id ? "page" : undefined}>{name}</a>)}</nav>
      <main key={round}>
        {tab === "offers" && <DealPage desk={desk} worth={worth} change={change} />}
        {tab === "letter" && <ReaderPage lots={desk.lots} add={addOffer} />}
        {tab === "ledger" && <LedgerPage desk={desk} change={change} />}
        {tab === "rules" && <RulesPage desk={desk} worth={worth} change={change} />}
      </main>
      <footer>Society, journals, buyers and amounts are invented. Your changes stay in this browser. This desk sorts rights and money. It is not legal advice.</footer>
    </>
  );
}
