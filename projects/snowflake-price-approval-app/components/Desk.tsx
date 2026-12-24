"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { screen } from "@/lib/screen";

type Screen = Awaited<ReturnType<typeof screen>>;
type Row = Screen["requests"][number];

const money = (v: unknown) => Number(v).toLocaleString("en-US", { maximumFractionDigits: 0 });
const card = "rounded-lg border border-slate-200 bg-white p-4";
const button = "rounded px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-40";
const LEVEL: Record<string, string> = { rep: "Sales rep", manager: "Sales manager", director: "Director" };

export default function Desk() {
  const [user, setUser] = useState("IVA.KOVAC");
  const [data, setData] = useState<Screen>();
  const [selected, setSelected] = useState("");
  const [message, setMessage] = useState("");

  const call = useCallback(async (as: string, path: string, body?: object) => {
    const response = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: { "x-demo-user": as, "content-type": "application/json" },
      body: body && JSON.stringify(body),
    });
    const json = await response.json().catch(() => ({ error: `The request failed (${response.status}).` }));
    setMessage(json.error ?? "");
    return response.ok ? json : undefined;
  }, []);

  const load = useCallback(async (as: string) => setData(await call(as, "/api/requests")), [call]);
  useEffect(() => void load(user), [load, user]);

  if (!data) return <p className="text-sm text-slate-600">{message || "Loading requests..."}</p>;

  const current = data.requests.find((r) => r.request_id === selected) ?? data.requests[0];
  const open = data.requests.filter((r) => r.status === "open");
  const mine = open.filter((r) => r.blocked_reason === "");

  async function decide(decision: string) {
    const next = await call(user, `/api/requests/${current.request_id}/decision`, { decision });
    if (next) {
      setData(next);
      setSelected(String(current.request_id));
    } else setData(await call(user, "/api/requests").then((d) => d ?? data));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const before = new Set(data!.requests.map((r) => r.request_id));
    const next: Screen | undefined = await call(user, "/api/requests", {
      account: form.get("account"),
      sku: form.get("sku"),
      quantity: Number(form.get("quantity")),
      discount_pct: Number(form.get("discount")),
      reason: form.get("reason"),
    });
    if (!next) return;
    setData(next);
    setSelected(String(next.requests.find((r) => !before.has(r.request_id))?.request_id ?? ""));
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Discount requests waiting for approval</h1>
          <p className="text-sm text-slate-600">SQL rules in the warehouse set who must approve each price. Invented data.</p>
        </div>
        {data.mode === "duckdb" && (
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <label htmlFor="user">Signed in as</label>
            <select id="user" value={user} onChange={(e) => { setUser(e.target.value); setSelected(""); }}>
              {data.users.map((u) => (
                <option key={String(u.username)} value={String(u.username)}>
                  {u.full_name}, {LEVEL[String(u.role)].toLowerCase()}, {u.region ?? "all regions"}
                </option>
              ))}
            </select>
            <button className={`${button} border border-slate-300 bg-white`} onClick={async () => { await call(user, "/api/reset", {}); setSelected(""); await load(user); }}>
              Reset sample data
            </button>
          </div>
        )}
      </div>

      <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {[
          ["Open requests you can see", String(open.length)],
          ["Waiting on you", String(mine.length)],
          ["Discount at stake, EUR", money(open.reduce((sum, r) => sum + Number(r.discount_value), 0))],
        ].map(([label, value]) => (
          <div key={label} className={card}>
            <dt className="text-xs text-slate-500">{label}</dt>
            <dd className="text-2xl font-semibold">{value}</dd>
          </div>
        ))}
      </dl>

      {message && <p role="alert" className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm">{message}</p>}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className={`${card} overflow-x-auto !p-0`}>
          <table className="w-full text-sm">
            <thead className="bg-slate-100 text-left text-xs text-slate-600">
              <tr>{["Request", "Account", "Discount", "Margin", "Approver", "Status"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr>
            </thead>
            <tbody>
              {data.requests.map((r) => (
                <tr key={String(r.request_id)} className={`border-t border-slate-100 ${r.request_id === current?.request_id ? "bg-sky-50" : ""}`}>
                  <td className="whitespace-nowrap px-3 py-2">
                    <button className="font-mono text-sky-700 underline" onClick={() => { setSelected(String(r.request_id)); setMessage(""); }}>{r.request_id}</button>
                  </td>
                  <td className="px-3 py-2">{r.account}</td>
                  <td className="px-3 py-2">{r.discount_pct}%</td>
                  <td className={`px-3 py-2 ${Number(r.margin_pct) < Number(r.floor_margin_pct) ? "font-semibold text-red-700" : ""}`}>{r.margin_pct}%</td>
                  <td className="whitespace-nowrap px-3 py-2">{LEVEL[String(r.required_role)]}</td>
                  <td className="px-3 py-2">{r.status === "open" ? (r.blocked_reason === "" ? "Waiting on you" : "Open") : r.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {current && <Detail row={current} decide={decide} />}
      </div>

      <form onSubmit={submit} className={`${card} space-y-3`}>
        <h2 className="font-semibold">New request</h2>
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Account"><select name="account">{data.accounts.map((a) => <option key={String(a.account)}>{a.account}</option>)}</select></Field>
          <Field label="Product"><select name="sku">{data.products.map((p) => <option key={String(p.sku)} value={String(p.sku)}>{p.name}, EUR {money(p.list_price)}</option>)}</select></Field>
          <Field label="Quantity"><input name="quantity" type="number" min={1} max={10000} defaultValue={10} required className="w-24" /></Field>
          <Field label="Discount %"><input name="discount" type="number" min={0} max={60} step="0.5" defaultValue={15} required className="w-24" /></Field>
          <Field label="Reason"><select name="reason">{data.reasons.map((r) => <option key={r}>{r}</option>)}</select></Field>
          <button className={`${button} bg-sky-700 text-white`}>Send for approval</button>
        </div>
      </form>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="flex max-w-full flex-col gap-1 text-xs text-slate-500">{label}{children}</label>;
}

function Detail({ row, decide }: { row: Row; decide: (d: string) => void }) {
  const low = Number(row.margin_pct) < Number(row.floor_margin_pct);
  const checks: [string, boolean][] = [
    [`Discount ${row.discount_pct}% against the sales rep limit of ${row.rep_limit_pct}%`, Number(row.discount_pct) <= Number(row.rep_limit_pct)],
    [`Discount ${row.discount_pct}% against the manager limit of ${row.manager_limit_pct}%`, Number(row.discount_pct) <= Number(row.manager_limit_pct)],
    [`Margin ${row.margin_pct}% against the floor of ${row.floor_margin_pct}%`, !low],
  ];
  return (
    <section className={`${card} space-y-3`} aria-label="Selected request">
      <div>
        <h2 className="font-semibold">{row.request_id}: {row.account}</h2>
        <p className="text-sm text-slate-600">{row.quantity} x {row.product_name}. {row.reason}. {row.region} region, raised by {row.raised_by}.</p>
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
        {[["List price", row.list_price], ["Net price", row.net_price], ["Unit cost", row.unit_cost], ["Order value", row.net_value], ["Discount given", row.discount_value]].map(([k, v]) => (
          <div key={String(k)} className="contents"><dt className="text-slate-500">{k}</dt><dd className="text-right tabular-nums">EUR {money(v)}</dd></div>
        ))}
      </dl>
      <ul className="space-y-1 text-sm">
        {checks.map(([text, ok]) => (
          <li key={text} className={ok ? "text-emerald-700" : "text-red-700"}>{ok ? "Within" : "Outside"}: {text}</li>
        ))}
      </ul>
      {row.status === "open" ? (
        <>
          <p className="text-sm font-medium">{LEVEL[String(row.required_role)]} approval needed. {row.blocked_reason}</p>
          <div className="flex gap-2">
            <button className={`${button} bg-emerald-700 text-white`} disabled={row.blocked_reason !== ""} onClick={() => decide("approved")}>Approve</button>
            <button className={`${button} border border-red-300 text-red-700`} disabled={row.blocked_reason !== ""} onClick={() => decide("rejected")}>Reject</button>
          </div>
        </>
      ) : (
        <p className="text-sm font-medium">{row.status === "approved" ? "Approved" : "Rejected"} by {row.decided_by}.</p>
      )}
    </section>
  );
}
