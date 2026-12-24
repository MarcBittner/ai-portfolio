import { useEffect, useState } from "react";
import { call, visitor } from "./api";
import { Desk } from "./Desk";
import { Lab } from "./Lab";

const SCREENS = [
  { path: "#/", title: "Attack a check" },
  { path: "#/recipient", title: "Be the recipient" },
];

export function App() {
  const [hash, setHash] = useState(location.hash || "#/");
  const [round, setRound] = useState(0);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const go = () => setHash(location.hash || "#/");
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);
  const desk = hash === "#/recipient";
  useEffect(() => {
    document.title = `${SCREENS[desk ? 1 : 0].title}, Pay-once check lab`;
    scrollTo(0, 0);
  }, [desk]);

  async function reset() {
    setBusy(true);
    try {
      await call("DELETE", "/checks", undefined, { "X-Visitor": visitor() });
    } catch {
      // The screen that starts next reports a server that does not answer.
    }
    setRound((r) => r + 1);
    setBusy(false);
  }

  return (
    <>
      <header>
        <strong>Pay-once check lab</strong>
        <nav>
          {SCREENS.map((s, i) => <a key={s.path} href={s.path} aria-current={desk === (i === 1) ? "page" : undefined}>{s.title}</a>)}
          <button className="ghost" disabled={busy} onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main key={round}>{desk ? <Desk /> : <Lab />}</main>
      <footer>Every person, company, check and bank here is invented. No bank details are asked for and no money moves.</footer>
    </>
  );
}
