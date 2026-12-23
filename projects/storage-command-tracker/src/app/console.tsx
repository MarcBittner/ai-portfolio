"use client";

import { useCallback, useEffect, useState } from "react";
import type { Command, Link, Mode, Site, Unit } from "@/lib/types";

type SiteView = Site & { meterKw: number; confirmedKw: number; actualKw: number; overKw: number };
type State = { now: number; sites: SiteView[]; units: Unit[]; commands: Command[] };
type Note = { text: string; source: string; checked: string };
type Sent = { key: string; body: string };

const LINKS: Record<Link, string> = { healthy: "Healthy", replies_lost: "Replies lost", slow: "Slow (25 s)", offline: "Offline" };
const STATUS: Record<Command["status"], [string, string]> = {
  waiting: ["Waiting for reply", "bg-amber-100 text-amber-900"],
  applied: ["Applied", "bg-emerald-100 text-emerald-900"],
  rejected: ["Rejected", "bg-rose-100 text-rose-900"],
  no_answer: ["No answer", "bg-rose-600 text-white"],
  superseded: ["Superseded", "bg-slate-200 text-slate-700"],
  expired: ["Expired", "bg-slate-200 text-slate-700"],
};
const kw = (n: number) => `${n.toLocaleString("en-US")} kW`;
const shown = (s: { mode: Mode; kw: number }) => (s.mode === "standby" ? "standby" : `${s.mode} ${kw(s.kw)}`);
const button = "rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium hover:bg-slate-50 disabled:opacity-50";
const field = "mt-1 block w-full max-w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm";

export default function Console() {
  const [state, setState] = useState<State | null>(null);
  const [siteId, setSiteId] = useState("north");
  const [unitId, setUnitId] = useState("BAT-1");
  const [mode, setMode] = useState<Mode>("discharge");
  const [power, setPower] = useState("200");
  const [commandId, setCommandId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [last, setLast] = useState<Sent | null>(null);
  const [note, setNote] = useState<(Note & { id: string }) | null>(null);
  const [busy, setBusy] = useState(false);

  const call = useCallback(async (path: string, body?: string, headers: Record<string, string> = {}) => {
    setBusy(true);
    try {
      const res = await fetch(path, body === undefined ? undefined : { method: "POST", body, headers: { "content-type": "application/json", ...headers } });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      return data;
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "Request failed");
      return null;
    } finally {
      setBusy(false);
    }
  }, []);

  const refresh = useCallback(async () => {
    const data = await call("/api/state");
    if (data) setState(data);
  }, [call]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  if (!state) return <p className="p-6">{message || "Loading..."}</p>;

  const site = state.sites.find((s) => s.id === siteId)!;
  const units = state.units.filter((u) => u.siteId === siteId);
  const unit = units.find((u) => u.id === unitId) ?? units[0];
  const commands = state.commands.filter((c) => units.some((u) => u.id === c.unitId)).reverse();
  const selected = commands.find((c) => c.id === commandId) ?? commands[0];

  async function act(path: string, body = "{}") {
    setMessage("");
    const data = await call(path, body);
    if (data) setState(data);
    else await refresh();
  }

  async function submit(sent: Sent) {
    setMessage("");
    const data = await call("/api/commands", sent.body, { "idempotency-key": sent.key });
    if (!data) return refresh();
    setState(data);
    setLast(sent);
    setCommandId(data.commandId);
    if (data.replayed) setMessage(`Same request key: already accepted as ${data.commandId}. Nothing was sent twice.`);
  }

  const send = () =>
    submit({
      key: Math.random().toString(36).slice(2) + Date.now().toString(36),
      body: JSON.stringify({ unitId: unit.id, mode, kw: mode === "standby" ? 0 : Number(power), expectedVersion: unit.desired.version }),
    });

  async function explain(id: string) {
    const data = await call(`/api/commands/${id}/explain`, "{}");
    if (data) setNote({ ...data, id });
  }

  async function reset() {
    setCommandId(null);
    setLast(null);
    setNote(null);
    setSiteId("north");
    setUnitId("BAT-1");
    setMode("discharge");
    setPower("200");
    await act("/api/reset");
  }

  const gap = site.actualKw - site.confirmedKw;

  return (
    <main className="mx-auto max-w-6xl space-y-4 p-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Storage command tracker</h1>
          <p className="text-sm text-slate-600">Did the battery or flywheel on site actually do what the cloud asked? Invented sites and numbers.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm text-slate-600">Demo clock {state.now} s</span>
          <button className={button} disabled={busy} onClick={() => act("/api/clock")}>Advance 10 s</button>
          <button className={button} disabled={busy} onClick={reset}>Reset</button>
        </div>
      </header>

      <nav className="flex flex-wrap gap-2">
        {state.sites.map((s) => (
          <button key={s.id} onClick={() => setSiteId(s.id)} className={`${button} ${s.id === siteId ? "!bg-slate-900 !text-white" : ""}`}>
            {s.name}
          </button>
        ))}
      </nav>

      <section className="grid gap-3 sm:grid-cols-3">
        <Tile label="Grid draw at the meter" value={kw(site.meterKw)} bad={site.overKw > 0}
          foot={site.overKw > 0 ? `Over the ${kw(site.limitKw)} demand limit by ${kw(site.overKw)}` : `Within the ${kw(site.limitKw)} demand limit`} />
        <Tile label="Storage output the units have confirmed" value={kw(site.confirmedKw)} bad={gap !== 0}
          foot={gap !== 0 ? `Units are really putting out ${kw(site.actualKw)}: cloud and site disagree` : "Matches the meter"} />
        <Tile label="Building load" value={kw(site.loadKw)} foot={`${units.length} storage units on site`} />
      </section>

      {message && <p role="alert" className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm">{message}</p>}

      <section className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div className="min-w-0 overflow-x-auto rounded-lg bg-white p-3 shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="text-slate-500">
              <tr>{["Unit", "Charge", "Cloud wants", "Unit last reported", "Link"].map((h) => <th key={h} className="p-2 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody>
              {units.map((u) => (
                <tr key={u.id} className={`border-t ${u.id === unit.id ? "bg-sky-50" : ""}`}>
                  <td className="p-2">
                    <button className="font-semibold text-sky-700 underline" onClick={() => setUnitId(u.id)}>{u.id}</button>
                    <span className="block whitespace-nowrap text-xs text-slate-500">{u.kind}, {kw(u.ratedKw)}</span>
                  </td>
                  <td className="p-2">{u.chargePct}%</td>
                  <td className="whitespace-nowrap p-2">{shown(u.desired)}</td>
                  <td className={`whitespace-nowrap p-2 ${u.desired.version !== u.reported.version ? "font-semibold text-amber-700" : ""}`}>{shown(u.reported)}</td>
                  <td className="p-2">
                    <select aria-label={`Link ${u.id}`} className="max-w-full rounded border border-slate-300 bg-white p-1" value={u.link}
                      onChange={(e) => act(`/api/units/${u.id}/link`, JSON.stringify({ link: e.target.value }))}>
                      {Object.entries(LINKS).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <form className="space-y-3 rounded-lg bg-white p-4 shadow-sm" onSubmit={(e) => { e.preventDefault(); void send(); }}>
          <h2 className="font-semibold">Command {unit.id}</h2>
          <label className="block text-sm">Mode
            <select className={field} value={mode} onChange={(e) => setMode(e.target.value as Mode)}>
              <option value="discharge">Discharge</option>
              <option value="charge">Charge</option>
              <option value="standby">Standby</option>
            </select>
          </label>
          <label className="block text-sm">Power (kW)
            <input className={field} type="number" min="1" value={power} disabled={mode === "standby"} onChange={(e) => setPower(e.target.value)} />
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={busy} className="rounded-md bg-sky-700 px-3 py-1.5 text-sm font-semibold text-white disabled:opacity-50">Send command</button>
            <button type="button" className={button} disabled={busy || !last} onClick={() => last && submit(last)}>Send same request again</button>
          </div>
        </form>
      </section>

      <section className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div className="min-w-0 overflow-x-auto rounded-lg bg-white p-3 shadow-sm">
          <h2 className="p-2 font-semibold">Commands</h2>
          {commands.length === 0 ? <p className="p-2 text-sm text-slate-500">No commands yet. Send one to {unit.id}.</p> : (
            <table className="w-full text-left text-sm">
              <thead className="text-slate-500">
                <tr>{["Command", "Unit", "Asked", "Attempts", "Status"].map((h) => <th key={h} className="p-2 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody>
                {commands.map((c) => (
                  <tr key={c.id} className={`border-t ${c.id === selected?.id ? "bg-sky-50" : ""}`}>
                    <td className="whitespace-nowrap p-2"><button className="font-semibold text-sky-700 underline" onClick={() => setCommandId(c.id)}>{c.id}</button></td>
                    <td className="whitespace-nowrap p-2">{c.unitId}</td>
                    <td className="whitespace-nowrap p-2">{shown(c)}</td>
                    <td className="p-2">{c.attempts}</td>
                    <td className="p-2">
                      <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold ${STATUS[c.status][1]}`}>{STATUS[c.status][0]}</span>
                      {c.reason && <span className="block min-w-[12rem] text-xs text-slate-600">{c.reason}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="space-y-3 rounded-lg bg-white p-4 shadow-sm">
          <h2 className="font-semibold">{selected ? `History of ${selected.id}` : "History"}</h2>
          {selected && (
            <>
              <ol className="space-y-1 text-sm">
                {selected.log.map((l, i) => <li key={i}><span className="text-slate-500">{l.at} s</span> {l.text}</li>)}
              </ol>
              <div className="flex flex-wrap gap-2">
                <button className={button} disabled={busy} onClick={() => act(`/api/commands/${selected.id}/check`)}>Check unit state</button>
                <button className={button} disabled={busy} onClick={() => explain(selected.id)}>Write site note with AI</button>
              </div>
              {note?.id === selected.id && (
                <div className="rounded-md border border-slate-200 bg-slate-50 p-3 text-sm">
                  <p>{note.text}</p>
                  <p className="mt-2 text-xs text-slate-500">{note.source}. {note.checked}.</p>
                </div>
              )}
            </>
          )}
        </div>
      </section>
    </main>
  );
}

function Tile({ label, value, foot, bad = false }: { label: string; value: string; foot: string; bad?: boolean }) {
  return (
    <div className={`rounded-lg border bg-white p-4 shadow-sm ${bad ? "border-rose-400" : "border-transparent"}`}>
      <p className="text-sm text-slate-500">{label}</p>
      <p className={`text-3xl font-bold ${bad ? "text-rose-700" : ""}`}>{value}</p>
      <p className="text-sm text-slate-600">{foot}</p>
    </div>
  );
}
