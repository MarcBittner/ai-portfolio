"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused } from "../lib/api";
import type { View } from "../lib/types";
import { Access } from "./Access";
import { Broken } from "./Broken";
import { Data } from "./Data";
import { Notes } from "./Notes";

const TABS = { broken: "Broken requests", access: "Client access", notes: "Team notes", data: "Data and rules" } as const;
type Tab = keyof typeof TABS;
const STORE = "paid-request-recovery-desk";

export type Act = (path: string, extra?: object, base?: Partial<View>) => Promise<boolean>;

export default function Page() {
  const [view, setView] = useState<View | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<Tab>("broken");
  const running = useRef(false);
  const alertBox = useRef<HTMLDivElement>(null);
  const latest = useRef<View | null>(null);

  const show = useCallback((v: View) => {
    latest.current = v;
    setView(v);
    try {
      localStorage.setItem(STORE, JSON.stringify({ tables: v.tables, settings: v.settings, journal: v.journal }));
    } catch {
      // Storage full or switched off: the page still works, only a reload starts over.
    }
  }, []);

  const guarded = useCallback(async (work: () => Promise<void>) => {
    if (running.current) return false;
    running.current = true;
    setBusy(true);
    setErrors([]);
    try {
      await work();
      return true;
    } catch (e) {
      setErrors(e instanceof Refused ? e.errors : ["Something went wrong on this page. Press Reset sample data."]);
      return false;
    } finally {
      running.current = false;
      setBusy(false);
    }
  }, []);

  const act: Act = useCallback((path, extra = {}, base = {}) => guarded(async () => {
    const { tables, settings, journal } = { ...latest.current!, ...base };
    show(await call<View>(path, { tables, settings, journal, ...extra }));
  }), [guarded, show]);

  // On a phone the pressed button can be far below the message.
  useEffect(() => { if (errors.length) alertBox.current?.scrollIntoView({ block: "center" }); }, [errors]);

  const reset = useCallback(() => guarded(async () => show(await call<View>("/api/sample"))), [guarded, show]);

  useEffect(() => {
    const fromHash = () => {
      const h = location.hash.slice(1);
      setTab(h in TABS ? (h as Tab) : "broken");
    };
    fromHash();
    addEventListener("hashchange", fromHash);
    void guarded(async () => {
      let kept: string | null = null;
      try {
        kept = localStorage.getItem(STORE);
      } catch {
        // Storage switched off: start with the sample.
      }
      if (kept) {
        try {
          return show(await call<View>("/api/check", JSON.parse(kept)));
        } catch (e) {
          // The server is away: keep the visitor's work for the next try.
          if (e instanceof Refused && (e.status === 0 || e.status >= 500)) throw e;
          // Kept by an older version of this page, or damaged: the sample is the way back.
        }
      }
      show(await call<View>("/api/sample"));
    });
    return () => removeEventListener("hashchange", fromHash);
  }, [guarded, show]);

  return (
    <>
      <header>
        <div>
          <h1>Paid Request Recovery Desk</h1>
          <p>For the team behind the forms, CRM and payments of a translation company. Finds paid requests that got lost and repairs them without booking twice.</p>
        </div>
        <button className="quiet" onClick={reset} disabled={busy}>Reset sample data</button>
      </header>
      <nav aria-label="Screens">
        {(Object.keys(TABS) as Tab[]).map((t) => (
          <a key={t} href={`#${t}`} aria-current={t === tab ? "page" : undefined}>{TABS[t]}</a>
        ))}
      </nav>
      <main aria-busy={busy}>
        {errors.length > 0 && (
          <div className="error" role="alert" ref={alertBox}>{errors.map((e) => <p key={e}>{e}</p>)}</div>
        )}
        {!view && !errors.length && <p>Reading the exports…</p>}
        {view && tab === "broken" && <Broken view={view} act={act} busy={busy} />}
        {view && tab === "access" && <Access view={view} act={act} busy={busy} />}
        {view && tab === "notes" && <Notes view={view} />}
        {view && tab === "data" && <Data view={view} act={act} busy={busy} fail={setErrors} />}
      </main>
      <footer>Clients, requests and amounts are invented. Times are in one office time zone. Your rows stay in this browser: the server works on them and keeps none.</footer>
    </>
  );
}
