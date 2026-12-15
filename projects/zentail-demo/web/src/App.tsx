import { useCallback, useEffect, useRef, useState } from "react";
import { About, QueueView, get, post } from "./api";
import { Catalog } from "./screens/Catalog";
import { Inventory } from "./screens/Inventory";
import { Platform } from "./screens/Platform";
import { TryBox } from "./TryBox";

export const AFFILIATION =
  "Independent portfolio demo built for Zentail; not affiliated with Zentail and not their product.";

type Tab = "catalog" | "inventory" | "platform";

const TABS: { id: Tab; label: string }[] = [
  { id: "catalog", label: "1  Catalog to channels" },
  { id: "inventory", label: "2  Inventory and orders" },
  { id: "platform", label: "3  Platform" },
];

export function App() {
  const [tab, setTab] = useState<Tab>("catalog");
  const [queue, setQueue] = useState<QueueView | null>(null);
  const [tick, setTick] = useState(0);
  const [about, setAbout] = useState<About | null>(null);
  const lastDepth = useRef(0);

  const refreshQueue = useCallback(async () => {
    try {
      const q = await get<QueueView>("/api/queue");
      if (lastDepth.current > 0 && q.depth === 0) setTick((t) => t + 1);
      lastDepth.current = q.depth;
      setQueue(q);
    } catch {
      /* the next poll retries */
    }
  }, []);

  useEffect(() => {
    void refreshQueue();
    const id = window.setInterval(() => void refreshQueue(), 1000);
    get<About>("/api/about").then(setAbout, () => undefined);
    return () => window.clearInterval(id);
  }, [refreshQueue]);

  const bump = useCallback(() => {
    setTick((t) => t + 1);
    void refreshQueue();
  }, [refreshQueue]);

  const reset = async () => {
    await post("/api/reset");
    lastDepth.current = 0;
    bump();
  };

  return (
    <div className="app">
      <header>
        <div>
          <h1>Channel publish pipeline</h1>
          <p className="sub">
            One product edit, four marketplaces, no oversell. A working system for Zentail-style
            multichannel commerce.
          </p>
        </div>
        <div className="chips">
          <span className="chip syn">All data synthetic</span>
          <span className="chip">Queue depth {queue ? queue.depth : "-"}</span>
          <button id="b-reset" onClick={() => void reset()}>
            Reset demo
          </button>
        </div>
      </header>

      <section className="honest">
        <strong>Where AI is used.</strong> In one place: proposing a fix for a failed listing, and
        only if you ask for a model proposal. Fan-out, field mapping, validation, rate limits, the
        oversell guard, drift repair and webhook handling are tested code. The guided path below
        needs no model call; its suggestions come from the rules engine (no model).
        {about && !about.model_available && " No model gateway is configured on this server."}
      </section>

      <TryBox tab={tab} />

      <nav role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            data-tab={t.id}
            className={tab === t.id ? "on" : ""}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </nav>

      <main>
        {tab === "catalog" && <Catalog tick={tick} queue={queue} onChange={bump} about={about} />}
        {tab === "inventory" && <Inventory tick={tick} onChange={bump} about={about} />}
        {tab === "platform" && <Platform tick={tick} />}
      </main>

      <footer>
        <p>{AFFILIATION}</p>
        <p>
          Every product, price, order, marketplace and number here is synthetic. The four marketplaces
          are invented; no real marketplace is contacted.
        </p>
      </footer>
    </div>
  );
}
