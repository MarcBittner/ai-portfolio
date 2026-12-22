import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { EDITIONS, EDITION_KEYS } from "@/lib/editions";
import { SITE_NAME, siteUrl } from "@/lib/seo";
import VitalsPanel from "@/components/VitalsPanel";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
  title: { default: `${SITE_NAME}: one newsroom, three editions`, template: `%s | ${SITE_NAME}` },
  description: "A news front end for US, EMEA and Asia editions built with Next.js, React and TypeScript.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <header className="masthead">
          <Link href="/" className="brand">
            {SITE_NAME}
          </Link>
          <nav aria-label="Editions">
            {EDITION_KEYS.map((e) => (
              <Link key={e} href={`/${e}`}>
                {EDITIONS[e].label} edition
              </Link>
            ))}
          </nav>
        </header>
        <main id="main">{children}</main>
        <VitalsPanel />
        <footer>Every publication, story and person on this site is invented.</footer>
      </body>
    </html>
  );
}
