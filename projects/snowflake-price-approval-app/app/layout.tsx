import Link from "next/link";
import "./globals.css";

export const metadata = { title: "Price approvals on Snowflake", description: "Discount requests checked by SQL rules, served from Snowpark Container Services." };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3">
            <Link href="/" className="font-semibold">Price approvals <span className="text-sky-700">on Snowflake</span></Link>
            <nav className="flex gap-4 text-sm text-slate-600">
              <Link href="/">Requests</Link>
              <Link href="/sql">Snowflake SQL</Link>
              <Link href="/service">Container service</Link>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
