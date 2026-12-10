"use client";

import { useEffect, useState } from "react";
import type { Order, Report } from "@/lib/reconcile";
import { BidTable } from "./components/BidTable";
import { NoteReader } from "./components/NoteReader";
import { OrderList } from "./components/OrderList";
import { Summary } from "./components/Summary";

type State = { job: string; samples: { label: string; note: string }[]; report: Report; orders: (Order & { id: number })[] };

export default function Page() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState("");

  async function call(url: string, payload?: unknown) {
    const res = await fetch(url, payload === undefined ? undefined : { method: "POST", body: JSON.stringify(payload) }).catch(
      () => null,
    );
    const data = await res?.json().catch(() => null);
    if (!res?.ok || !data) {
      setError(data?.error ?? "The server did not answer. Try again.");
      return false;
    }
    setError("");
    setState(data);
    return true;
  }

  useEffect(() => {
    call("/api/state");
  }, []);

  return (
    <main>
      <header>
        <h1>Which change orders have we built but not been approved to bill?</h1>
        <p>
          A superintendent writes a note. This turns it into a change order priced at the bid rate, and compares what is installed
          with what the bid and approved changes allow.
        </p>
      </header>
      {error && <p className="refused">{error}</p>}
      {!state ? (
        <p>Loading the job…</p>
      ) : (
        <>
          <div className="jobbar">
            <strong>{state.job}</strong>
            <button onClick={() => call("/api/reset", {})}>Reset sample job</button>
          </div>
          <Summary report={state.report} />
          <BidTable rows={state.report.rows} />
          <NoteReader
            key={state.job}
            samples={state.samples}
            rows={state.report.rows}
            onLog={(draft) => call("/api/change-orders", draft)}
          />
          <OrderList
            orders={state.orders}
            rows={state.report.rows}
            onDecide={(id, decision, reason) => call(`/api/change-orders/${id}`, { decision, reason })}
          />
        </>
      )}
      <footer>Synthetic data. The model only picks the bid line and quantity; code checks both against the note and does the math.</footer>
    </main>
  );
}
