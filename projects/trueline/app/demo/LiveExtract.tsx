"use client";

import { useState } from "react";
import { buttonCls, FlagBadge, usd } from "@/app/components/ui";

interface Line {
  description: string;
  sku?: string;
  quantity: number;
  unitPrice: number;
  poUnitPrice?: number;
  catalogPrice?: number;
  recoverableUsd: number;
  flag: string;
  reasons: string[];
}
interface Result {
  provider: string;
  model: string;
  latencyMs: number;
  lines: Line[];
}

const SAMPLE = [
  "Apex Industrial Supply — Invoice INV-2001 (PO PO-4471)",
  "SKU | Description | Qty | Unit | Unit Price | Extension",
  "BRK-200 | 1/2in steel mounting bracket | 200 | ea | 5.10 | 1020.00",
  "LED-48 | 48in LED shop fixture | 40 | ea | 36.00 | 1440.00",
  "LBR-INST | installation labor | 80 | hr | 78.00 | 6240.00",
].join("\n");

function who(r: Result): string {
  if (r.provider === "gateway") return `read by the shared free-LLM gateway, ${r.model}`;
  if (r.provider === "mock") return "read by the deterministic parser (no model reachable)";
  return `read by ${r.provider}, ${r.model}`;
}

export default function LiveExtract() {
  const [text, setText] = useState(SAMPLE);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<Result | null>(null);
  const [err, setErr] = useState("");

  async function run() {
    setBusy(true);
    setErr("");
    try {
      const r = await fetch("/api/extract", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ rawText: text }),
      });
      if (!r.ok) throw new Error(`${r.status}`);
      setRes(await r.json());
    } catch (e) {
      setErr(`Extraction failed (${(e as Error).message}).`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="glass mt-8 p-4" id="live-extract">
      <h2 className="text-lg font-semibold tracking-tight">Live extraction</h2>
      <p className="mt-1 text-sm text-[--color-muted]">
        Edit the invoice text and run it. A model reads the lines; the deterministic code still
        does all the money math and flagging against the purchase order above.
      </p>
      <textarea
        className="mt-3 h-36 w-full rounded border border-[--color-line] bg-transparent p-2 font-mono text-xs"
        value={text}
        onChange={(e) => setText(e.target.value)}
        aria-label="Invoice text"
      />
      <button className={buttonCls("primary", "mt-2")} onClick={run} disabled={busy}>
        {busy ? "Extracting…" : "Extract and reconcile"}
      </button>
      {err && <p className="mt-2 text-sm text-red-400" role="alert">{err}</p>}
      {res && (
        <div className="mt-3" data-testid="live-result">
          <p className="text-xs text-[--color-muted]">
            {who(res)} · {res.latencyMs} ms
          </p>
          <table className="mt-2 w-full text-left text-sm">
            <tbody>
              {res.lines.map((l, i) => (
                <tr key={i} className="border-t border-[--color-line] align-top">
                  <td className="py-1.5 pr-3">{l.sku ? `${l.sku} · ` : ""}{l.description}</td>
                  <td className="pr-3">{l.quantity} × {usd(l.unitPrice)}</td>
                  <td className="pr-3">{usd(l.recoverableUsd)}</td>
                  <td className="pr-3"><FlagBadge flag={l.flag} /></td>
                  <td className="text-xs text-[--color-muted]">{l.reasons.join("; ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
