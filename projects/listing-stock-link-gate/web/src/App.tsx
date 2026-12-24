import { useEffect, useMemo, useState } from "react";
import { fromBarcode, type Listing } from "./checks";
import { Desk } from "./Desk";
import type { Entry } from "./ledger";
import type { Rule, Team } from "./rule";
import { RulePanel } from "./RulePanel";
import { NEW, SKUS } from "./sample";

export type Saved = { rule: Rule; team: Team; log: Entry[]; pasted: Listing[] };
const KEY = "link-gate-1";
const FRESH: Saved = { rule: { on: [], missing: "person" }, team: { limit: 1, perDay: 300, minutes: 3, hours: 6 }, log: [], pasted: [] };

function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Saved | null;
    return s && Array.isArray(s.rule?.on) && Array.isArray(s.log) && Array.isArray(s.pasted) && s.team ? s : FRESH;
  } catch {
    return FRESH;
  }
}

export function App() {
  const [saved, setSaved] = useState(load), [round, setRound] = useState(0);
  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* private mode: the page works, a reload starts over */ }
  }, [saved]);
  const set = (part: Partial<Saved>) => setSaved((s) => ({ ...s, ...part }));
  const listings = useMemo(() => [...saved.pasted, ...NEW], [saved.pasted]);
  const paste = (rows: Listing[]) => {
    const stamp = Date.now().toString(36);
    const live = rows.map((l) => ({ ...l, id: `${l.id}-${stamp}`, linked: fromBarcode(l, SKUS) ?? undefined }));
    setSaved((s) => ({ ...s, pasted: [...live, ...s.pasted].slice(0, 400) }));
    return live[0]?.id;
  };

  const startOver = () => {
    if (saved.pasted.length && !confirm("This also removes the listings you pasted. Start over?")) return;
    setSaved(FRESH);
    setRound((r) => r + 1);
    scrollTo(0, 0);
  };

  return <>
    <header>
      <p className="for">For the product team that owns catalog and inventory</p>
      <h1>Which listings may link to stock without a person?</h1>
      <p className="lead">A merchant sells a 12 pack under the barcode of one bar. The barcode matches, so it links. Now each sale takes 1 off the count and 12 off the shelf.
        Choose the checks a listing must pass, see what they let through, and put the wrong links right.</p>
    </header>
    <main>
      <RulePanel key={`r${round}`} rule={saved.rule} team={saved.team} cases={listings} onRule={(rule) => set({ rule })} onTeam={(team) => set({ team })} />
      <Desk key={`d${round}`} rule={saved.rule} listings={listings} log={saved.log} onLog={(change) => setSaved((s) => ({ ...s, log: change(s.log) }))} onPaste={paste} />
    </main>
    <footer>All merchants, listings and stock are invented. Your settings and pasted listings stay in this browser. Only Ask AI sends anything to the server: the title, the weight and the sample catalog.
      <button className="quiet" onClick={startOver}>Start over</button></footer>
  </>;
}
