"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery } from "convex/react";
import { api } from "@/convex/_generated/api";
import type { Id } from "@/convex/_generated/dataModel";
import { Nav } from "@/app/components/nav";
import { Button, FlagBadge, StatusBadge, usd } from "@/app/components/ui";

export default function InvoiceReview() {
  const params = useParams();
  const invoiceId = params.id as Id<"invoices">;
  const data = useQuery(api.invoices.getInvoice, { invoiceId });
  const reviewLine = useMutation(api.invoices.reviewLine);
  const correctLine = useMutation(api.invoices.correctLine);
  const setStatus = useMutation(api.invoices.setInvoiceStatus);

  if (data === undefined)
    return (
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Nav />
        <p className="text-sm text-[--color-muted]">loading…</p>
      </main>
    );
  if (data === null)
    return (
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Nav />
        <p className="text-sm text-[--color-muted]">Not found.</p>
        <Link href="/app" className="text-[--color-accent]">← back</Link>
      </main>
    );

  const { invoice, lines } = data;
  const recoverable = lines.reduce((s, l) => s + l.recoverableUsd, 0);
  const redCount = lines.filter((l) => l.flag === "red").length;
  const yellowCount = lines.filter((l) => l.flag === "yellow").length;
  // inline styles so the colors are guaranteed to render (no Tailwind ambiguity)
  const flagColor = (f: string) =>
    f === "red"
      ? "var(--color-bad)"
      : f === "yellow"
        ? "var(--color-warn)"
        : "var(--color-ok)";
  const flagBg = (f: string) =>
    f === "red"
      ? "color-mix(in oklch, var(--color-bad) 12%, transparent)"
      : f === "yellow"
        ? "color-mix(in oklch, var(--color-warn) 12%, transparent)"
        : "color-mix(in oklch, var(--color-ok) 8%, transparent)";

  async function correct(l: {
    _id: Id<"invoiceLines">;
    description: string;
    unitPrice: number;
    poUnitPrice?: number | null;
    catalogPrice?: number | null;
  }) {
    const hasBaseline = l.poUnitPrice != null || l.catalogPrice != null;
    // matched line: pre-fill the agreed PO price (else market). unlisted line: there's
    // no baseline, so pre-fill the invoiced rate — entering it accepts the line.
    const suggested = l.poUnitPrice ?? l.catalogPrice ?? l.unitPrice;
    const v = window.prompt(
      `Correct the unit price for "${l.description}".\n` +
        `Invoiced ${usd(l.unitPrice)}` +
        (l.poUnitPrice != null ? `  ·  agreed PO ${usd(l.poUnitPrice)}` : "") +
        (l.catalogPrice != null ? `  ·  market ${usd(l.catalogPrice)}` : "") +
        (hasBaseline
          ? `\n\nWe pre-filled the agreed PO price — press OK to apply it, or edit it:`
          : `\n\nThis line isn't on the PO or catalog. Enter the rate you're accepting it at — the line will be marked reviewed (green):`),
      String(suggested),
    );
    if (v === null) return;
    const n = parseFloat(v.replace(/[$,]/g, ""));
    if (Number.isFinite(n)) await correctLine({ lineId: l._id, unitPrice: n });
  }

  return (
    <main className="mx-auto max-w-6xl px-6 py-8">
      <Nav />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Link href="/app" className="text-sm text-[--color-muted] hover:text-[--color-ink]">
          ← invoices
        </Link>
        <h1 className="text-xl font-semibold">{invoice.invoiceNumber}</h1>
        <StatusBadge status={invoice.status} />
        <span className="text-sm text-[--color-muted]">
          {invoice.vendor} · vs {invoice.poNumber} ·{" "}
          {providerLabel(invoice.extractionProvider, invoice.extractionModel)}
          {invoice.latencyMs != null ? ` · ${(invoice.latencyMs / 1000).toFixed(1)}s` : ""}
          {invoice.costUsd != null
            ? ` · ${invoice.costUsd === 0 ? "$0" : "~$" + invoice.costUsd}`
            : ""}
        </span>
        <div className="ml-auto flex items-center gap-3">
          <div className="text-right">
            <div className="text-xs text-[--color-muted]">recoverable</div>
            <div className="font-semibold text-[--color-bad]">{usd(recoverable)}</div>
          </div>
          <Button variant="ok" onClick={() => setStatus({ invoiceId, status: "approved" })}>
            Approve invoice
          </Button>
          <Button variant="danger" onClick={() => setStatus({ invoiceId, status: "rejected" })}>
            Reject
          </Button>
        </div>
      </div>

      {lines.length > 0 && (
        <div className="glass mb-4 p-4 text-sm">
          <p className="text-[--color-muted]">
            trueline re-checked all <b className="text-[--color-ink]">{lines.length} lines</b> of{" "}
            <b className="text-[--color-ink]">{invoice.invoiceNumber}</b> against{" "}
            <b className="text-[--color-ink]">{invoice.poNumber}</b> and market rates. The AI only
            read the invoice text —{" "}
            <b className="text-[--color-ink]">every calculation below is deterministic code</b>.
          </p>
          <p className="mt-2">
            {redCount > 0 ? (
              <span className="font-medium text-[--color-bad]">
                🔴 {redCount} overcharge{redCount > 1 ? "s" : ""} totaling {usd(recoverable)} you can
                push back on.{" "}
              </span>
            ) : (
              <span className="text-[--color-ok]">
                🟢 No overcharges — every line is within PO &amp; market.{" "}
              </span>
            )}
            {yellowCount > 0 && (
              <span className="text-[--color-warn]">
                🟡 {yellowCount} line{yellowCount > 1 ? "s" : ""} need a human look.
              </span>
            )}
          </p>
          <p className="mt-2 text-xs text-[--color-muted]">
            Read each row left→right: what the vendor charged → what code recomputed → the PO price →
            the catalog (market) price → variance → confidence → flag. The italics under each line
            are the reasons it flagged.
          </p>
        </div>
      )}

      {invoice.status === "extracting" && (
        <p className="glass p-3 text-sm text-[--color-muted]">
          Extracting line items… this view updates live when the action finishes.
        </p>
      )}

      <div className="glass overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs uppercase text-[--color-muted]">
            <tr className="border-b border-[--color-line]">
              <th className="p-3">Line</th>
              <th className="p-3">Qty × Unit</th>
              <th className="p-3">Claimed</th>
              <th className="p-3">Computed</th>
              <th className="p-3">PO</th>
              <th className="p-3">Catalog</th>
              <th className="p-3">Variance</th>
              <th className="p-3">Conf.</th>
              <th className="p-3">Flag</th>
              <th className="p-3">Decision</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l) => (
              <tr
                key={l._id}
                className="border-b border-[--color-line]/50 align-top"
                style={{
                  backgroundColor: flagBg(l.flag),
                  borderLeft: `3px solid ${flagColor(l.flag)}`,
                }}
              >
                <td className="p-3">
                  <div className="font-medium">{l.description}</div>
                  <div className="text-xs text-[--color-muted]">
                    {l.sku ?? "no sku"} · matched by {l.matchedBy}
                  </div>
                  <div className="mt-1 max-w-xs text-xs italic text-[--color-muted]">“{l.sourceQuote}”</div>
                  {l.reasons.length > 0 && (
                    <ul className="mt-1 text-xs text-[--color-muted]">
                      {l.reasons.map((r, i) => (
                        <li key={i}>· {r}</li>
                      ))}
                    </ul>
                  )}
                </td>
                <td className="p-3 whitespace-nowrap">
                  {l.quantity} {l.unit} ×{" "}
                  <span style={{ color: flagColor(l.flag), fontWeight: 600 }}>
                    {usd(l.unitPrice)}
                  </span>
                </td>
                <td
                  className="p-3 whitespace-nowrap text-base font-bold"
                  style={{ color: flagColor(l.flag) }}
                  title="the cost billed on this line"
                >
                  {usd(l.claimedExtension)}
                </td>
                <td className={`p-3 whitespace-nowrap ${l.mathOk ? "" : "text-[--color-bad]"}`}>
                  {usd(l.computedExtension)}
                  {!l.mathOk && <span className="ml-1 text-xs">math!</span>}
                </td>
                <td className="p-3 whitespace-nowrap text-[--color-ok]" title="agreed PO price">
                  {usd(l.poUnitPrice)}
                </td>
                <td className="p-3 whitespace-nowrap text-[--color-ok]" title="market/catalog rate">
                  {usd(l.catalogPrice)}
                </td>
                <td className="p-3 whitespace-nowrap">
                  {l.varianceVsPoPct !== undefined ? `${l.varianceVsPoPct > 0 ? "+" : ""}${l.varianceVsPoPct}%` : "—"}
                </td>
                <td className="p-3">{(l.confidence * 100).toFixed(0)}%</td>
                <td className="p-3">
                  <FlagBadge flag={l.flag} />
                  {l.recoverableUsd > 0 && (
                    <div className="mt-1 text-xs text-[--color-bad]">{usd(l.recoverableUsd)}</div>
                  )}
                </td>
                <td className="p-3">
                  {/* Always-visible decisions: the active one is filled/checked, so a line
                      can be re-decided or re-corrected any number of times. */}
                  <div className="flex flex-col gap-1">
                    <button
                      type="button"
                      aria-pressed={l.decision === "approved"}
                      onClick={() => reviewLine({ lineId: l._id, decision: "approved" })}
                      className={DEC_BTN}
                      style={decStyle(l.decision === "approved", "--color-ok")}
                    >
                      {l.decision === "approved" ? "✓ approved" : "approve"}
                    </button>
                    <button
                      type="button"
                      aria-pressed={l.decision === "edited"}
                      onClick={() => correct(l)}
                      title="set or adjust the unit price (you can re-correct anytime)"
                      className={DEC_BTN}
                      style={decStyle(l.decision === "edited", "--color-accent")}
                    >
                      {l.decision === "edited"
                        ? `✓ edited · ${usd(l.unitPrice)}`
                        : l.poUnitPrice != null || l.catalogPrice != null
                          ? `correct → ${usd(l.poUnitPrice ?? l.catalogPrice)}`
                          : "correct"}
                    </button>
                    <button
                      type="button"
                      aria-pressed={l.decision === "rejected"}
                      onClick={() => reviewLine({ lineId: l._id, decision: "rejected" })}
                      className={DEC_BTN}
                      style={decStyle(l.decision === "rejected", "--color-bad")}
                    >
                      {l.decision === "rejected" ? "✓ rejected" : "reject"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}

// Decision buttons: a static base class (Tailwind needs static strings) plus an
// inline style so the *active* decision is filled in its tone via CSS vars.
const DEC_BTN =
  "rounded-md border px-2.5 py-1 text-left text-xs cursor-pointer transition-all duration-150 hover:-translate-y-px hover:brightness-110 hover:shadow-sm active:translate-y-0 active:scale-95";

function decStyle(active: boolean, v: string) {
  return active
    ? {
        background: `color-mix(in oklch, var(${v}) 22%, transparent)`,
        color: `var(${v})`,
        borderColor: `var(${v})`,
        fontWeight: 600,
      }
    : { background: "transparent", color: "var(--color-muted)", borderColor: "var(--color-line)" };
}

function providerLabel(provider?: string, model?: string): string {
  const short = (model ?? "").split("/").pop()?.replace(":free", "") || model || "";
  if (!provider) return "not yet extracted";
  if (provider === "ollama") return `extracted by local Ollama (${short})`;
  if (provider === "openrouter") return `extracted by free model (${short})`;
  if (provider === "anthropic") return `extracted by Claude (${short})`;
  if (provider === "gateway") return `extracted via shared free-LLM gateway (${model})`;
  if (provider === "openai") return `extracted by OpenAI (${short})`;
  if (provider === "mock" || provider === "seed")
    return "extracted in offline mode (deterministic — free LLM quota reached for today)";
  return `extracted by ${provider}/${model}`;
}
