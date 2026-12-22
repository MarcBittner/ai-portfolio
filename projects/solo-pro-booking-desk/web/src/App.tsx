import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { Automate } from "./Automate";
import { Book } from "./Book";
import { Messages } from "./Messages";
import { Money } from "./Money";
import { Today } from "./Today";
import type { Home } from "./types";

const TABS = ["Today", "Book", "Money", "Messages", "Automate"] as const;
export type Tab = (typeof TABS)[number];
export type Act = (work: () => Promise<string | void>) => Promise<void>;

export function App() {
  const [home, setHome] = useState<Home | null>(null);
  const [tab, setTab] = useState<Tab>("Today");
  const [note, setNote] = useState("");
  const [tick, setTick] = useState(0);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    call<Home>("/api/home").then(setHome).catch((e: Error) => setNote(e.message));
    setTick((t) => t + 1);
  }, []);

  useEffect(() => {
    load();
    const live = new EventSource("/api/stream");
    live.onmessage = load;
    return () => live.close();
  }, [load]);

  const act: Act = async (work) => {
    setBusy(true);
    try {
      setNote((await work()) || "");
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      load();
      setBusy(false);
    }
  };

  if (!home) return <main>{note || "Loading your day..."}</main>;
  const go = (t: Tab) => {
    setTab(t);
    setNote("");
  };
  const props = { home, act, busy, tick };

  return (
    <>
      <header>
        <div>
          <h1>Get booked, get paid, message clients</h1>
          <p>Wagon Wash mobile dog grooming · invented data · no real money</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => act(async () => {
          await call("/api/reset", {});
          return "Sample day restored.";
        })}>Start over</button>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => go(t)}>
            {t}
            {t === "Messages" && home.waiting > 0 && <b>{home.waiting}</b>}
            {t === "Money" && home.needs_look > 0 && <b>{home.needs_look}</b>}
          </button>
        ))}
      </nav>
      {note && <p className="note" role="status">{note}</p>}
      <main>
        {tab === "Today" && <Today {...props} go={go} />}
        {tab === "Book" && <Book {...props} />}
        {tab === "Money" && <Money {...props} />}
        {tab === "Messages" && <Messages {...props} />}
        {tab === "Automate" && <Automate {...props} />}
      </main>
    </>
  );
}
