import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Clock } from "@/components/Clock";
import { Nav, SCREENS } from "@/components/Nav";
import { DAYS, dayDate } from "@/lib/domain";
import { view } from "@/lib/view";

export const metadata: Metadata = {
  title: "Transfer Portal Intelligence (synthetic demo)",
  description: "Search, smart lists, insights, team pages, athlete profiles, activity feed, AI-resolved destinations and a data pipeline view over synthetic athletes.",
  icons: { icon: "data:," },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };
export const dynamic = "force-dynamic";

export default async function Layout({ children }: { children: React.ReactNode }) {
  const { day } = await view();
  return (
    <html lang="en">
      <body>
        <header className="top">
          <div className="in">
            <span className="brand">Transfer Portal Intelligence</span>
            <Nav screens={SCREENS} />
            <Clock day={day} date={dayDate(day)} last={DAYS} />
          </div>
        </header>
        <main>{children}</main>
        <footer>
          Independent demo by Marc Bittner. Synthetic data.
          <div>All athletes, schools, conferences and agencies are invented. Eligibility and the calendar are simplified and make no claim of NCAA compliance. Data lives in Postgres running inside this one container (PGlite); your changes belong to your browser session only.</div>
        </footer>
      </body>
    </html>
  );
}
