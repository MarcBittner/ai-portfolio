import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "Intent search over a synthetic private-company universe",
  description: "Ranked companies from a plain-English intent, every fact with its source or an honest not found, living profiles, CRM enrichment with provenance, per-fund isolation and a hash-chained audit log. Synthetic data.",
  icons: { icon: "data:," },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
