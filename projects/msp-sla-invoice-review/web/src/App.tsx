import { useCallback, useEffect, useRef, useState } from "react";
import { getSample, Refused, review } from "./api";
import ContractTab from "./ContractTab";
import FilesTab from "./FilesTab";
import InvoiceTab from "./InvoiceTab";
import TicketsTab from "./TicketsTab";
import type { Problem, Result, Work } from "./types";
import Verdict from "./Verdict";
import { change } from "./view";

const TABS = ["Tickets", "Invoice", "Contract", "Letter", "Your files"] as const;
type Tab = (typeof TABS)[number];
const KEPT = "msp-review";

function kept(): Work | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEPT) ?? "null");
  } catch {
    return null;
  }
}

function keep(work: Work) {
  try {
    sessionStorage.setItem(KEPT, JSON.stringify(work));
  } catch {
    // Too large for this browser: the review still runs, it only will not survive a reload.
    sessionStorage.removeItem(KEPT);
  }
}

export default function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [problems, setProblems] = useState<{ list: Problem[]; more: number } | null>(null);
  const [offline, setOffline] = useState("");
  const [busy, setBusy] = useState(true);
  const [news, setNews] = useState("");
  const [tab, setTab] = useState<Tab>("Tickets");
  const [round, setRound] = useState(0);
  const last = useRef<Result | null>(null);
  const running = useRef<AbortController | null>(null);
  const timer = useRef(0);

  const send = useCallback(async (next: Work, announce: boolean) => {
    running.current?.abort();
    const mine = new AbortController();
    running.current = mine;
    setBusy(true);
    try {
      const r = await review(next, mine.signal);
      if (mine.signal.aborted) return;
      setNews(announce && last.current ? change(last.current, r) : "");
      last.current = r;
      setResult(r);
      setProblems(null);
      setOffline("");
      keep(next);
    } catch (e) {
      if (mine.signal.aborted) return;
      setNews("");
      if (e instanceof Refused) {
        setProblems({ list: e.problems, more: e.more });
        setOffline("");
      } else setOffline("The server did not answer.");
    }
    setBusy(false);
  }, []);

  const update = useCallback((next: Work, wait = 0) => {
    setWork(next);
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => send(next, true), wait);
  }, [send]);

  const reset = useCallback(async () => {
    clearTimeout(timer.current);
    running.current?.abort();
    setBusy(true);
    try {
      const fresh = { ...(await getSample()), rulings: [] };
      last.current = null;
      setWork(fresh);
      setRound((n) => n + 1);
      setTab("Tickets");
      await send(fresh, false);
    } catch {
      setOffline("The server did not answer.");
      setBusy(false);
    }
  }, [send]);

  useEffect(() => {
    const old = kept();
    if (old?.files && old.contract && old.review && old.rulings) {
      setWork(old);
      send(old, false);
    } else reset();
  }, [reset, send]);

  const accept = (id: string, note: string) =>
    work && update({ ...work, rulings: [...work.rulings.filter((r) => r.id !== id), { id, note }] });
  const withdraw = (id: string) => work && update({ ...work, rulings: work.rulings.filter((r) => r.id !== id) });

  return (
    <>
      <header>
        <div>
          <h1>MSP service review</h1>
          {result && <p>{result.period}, invoice {result.invoice_number}, {result.provider}</p>}
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {offline && (
          <div className="alert" role="alert">
            {offline} {result ? "The figures below are from before your last change." : ""}{" "}
            <button onClick={() => (work ? send(work, true) : reset())}>Try again</button>
          </div>
        )}
        {problems && (
          <div className="alert" role="alert">
            <b>Not recalculated.</b> {result ? "The figures below are from before this change." : ""}
            <ul>{problems.list.map((p, i) => (
              <li key={i}>{[p.file, p.line ? `line ${p.line}` : ""].filter(Boolean).join(", ")}{p.file ? ": " : ""}{p.message}</li>
            ))}</ul>
            {problems.more > 0 && <p>And {problems.more} more.</p>}
          </div>
        )}
        {!result && busy && <p className="muted">Running the clock over the sample month.</p>}
        {result && work && (
          <div aria-busy={busy}>
            <Verdict result={result} tiers={work.contract.credit_tiers} />
            <p className="news" role="status">{news}</p>
            {result.stale.length > 0 && (
              <div className="alert">
                {result.stale.length} accepted point{result.stale.length > 1 ? "s no longer match" : " no longer matches"} the data.{" "}
                <button onClick={() => update({ ...work, rulings: work.rulings.filter((r) => !result.stale.includes(r.id)) })}>
                  Remove
                </button>
              </div>
            )}
            <nav role="tablist" aria-label="Review">
              {TABS.map((t) => (
                <button key={t} role="tab" aria-selected={t === tab} onClick={() => setTab(t)}>
                  {t}
                  {t === "Tickets" && <span>{result.tickets.filter((x) => x.changed).length}</span>}
                  {t === "Invoice" && <span>{result.invoice.findings.filter((x) => !x.accepted).length}</span>}
                </button>
              ))}
            </nav>
            {tab === "Tickets" && <TicketsTab key={round} result={result} accept={accept} withdraw={withdraw} />}
            {tab === "Invoice" && <InvoiceTab result={result} accept={accept} withdraw={withdraw} />}
            {tab === "Contract" && <ContractTab key={round} result={result} work={work} update={update} />}
            {tab === "Letter" && <Letter text={result.letter} />}
            {tab === "Your files" && <FilesTab key={round} work={work} update={update} />}
          </div>
        )}
      </main>
    </>
  );
}

function Letter({ text }: { text: string }) {
  const [copied, setCopied] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied");
    } catch {
      setCopied("Copying is blocked here; use Download");
    }
  };
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    a.download = "service-review-letter.txt";
    a.click();
    URL.revokeObjectURL(a.href);
  };
  return (
    <section>
      <div className="bar">
        <p>Written from the points still in dispute. A point you accept leaves the letter.</p>
        <span><button onClick={copy}>Copy letter</button> <button onClick={download}>Download</button></span>
      </div>
      <p role="status" className="muted">{copied}</p>
      <pre className="letter">{text}</pre>
    </section>
  );
}
