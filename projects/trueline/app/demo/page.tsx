import Link from "next/link";
import { buildGuestDemo } from "@/convex/lib/guestDemo";
import LiveExtract from "./LiveExtract";
import { buttonCls, FlagBadge, usd } from "@/app/components/ui";

export const metadata = { title: "trueline — demo (no sign-in)" };

export default function GuestDemo() {
  const invoices = buildGuestDemo();
  return (
    <main className="mx-auto max-w-4xl px-6 py-12">
      <header className="mb-8 flex items-center justify-between">
        <Link href="/" className="font-semibold tracking-tight">
          <span className="text-[--color-accent]">true</span>line
        </Link>
        <Link href="/app" className={buttonCls("secondary")}>
          Sign in for the full workspace
        </Link>
      </header>

      <h1 className="text-2xl font-semibold tracking-tight">Demo — no sign-in needed</h1>
      <p className="mt-2 text-sm text-[--color-muted]">
        Three synthetic invoices from a fictional vendor, run through the same deterministic
        verify → reconcile → flag code the workspace uses, against a purchase order and catalog
        rates. Read-only; nothing is stored.
      </p>

      <div className="mt-8 space-y-6">
        {invoices.map((inv) => (
          <section key={inv.invoiceNumber} className="glass p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-medium">
                  {inv.invoiceNumber} <span className="text-[--color-muted]">· {inv.vendor} · {inv.poNumber}</span>
                </div>
                <div className="text-xs text-[--color-muted]">{inv.note}</div>
              </div>
              <div className="flex items-center gap-3 text-sm">
                <span>Invoiced {usd(inv.invoicedUsd)}</span>
                <span className="font-medium">Recoverable {usd(inv.recoverableUsd)}</span>
                <FlagBadge flag={inv.worstFlag} />
              </div>
            </div>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-[--color-muted]">
                  <tr>
                    <th className="py-1 pr-3">Line</th>
                    <th className="pr-3">Qty</th>
                    <th className="pr-3">Unit price</th>
                    <th className="pr-3">PO / market</th>
                    <th className="pr-3">Recoverable</th>
                    <th className="pr-3">Flag</th>
                    <th>Why</th>
                  </tr>
                </thead>
                <tbody>
                  {inv.lines.map((l, i) => (
                    <tr key={i} className="border-t border-[--color-line] align-top">
                      <td className="py-1.5 pr-3">{l.sku ? `${l.sku} · ` : ""}{l.description}</td>
                      <td className="pr-3">{l.quantity}</td>
                      <td className="pr-3">{usd(l.unitPrice)}</td>
                      <td className="pr-3">{usd(l.poUnitPrice)} / {usd(l.catalogPrice)}</td>
                      <td className="pr-3">{usd(l.recoverableUsd)}</td>
                      <td className="pr-3"><FlagBadge flag={l.flag} /></td>
                      <td className="text-xs text-[--color-muted]">{l.reasons.join("; ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}
      </div>

      <LiveExtract />
    </main>
  );
}
