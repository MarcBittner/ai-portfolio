import type { Metadata, Viewport } from "next";
import { Suspense } from "react";
import "./globals.css";
import { Footer } from "@/components/Footer";
import { Shell } from "@/components/Shell";
import { Tour } from "@/components/Tour";
import { LAST_DAY, dayDate } from "@/lib/domain";
import { REAL_AS_OF } from "@/lib/facts";
import { day as nice } from "@/components/kit/fact";
import { tours } from "@/lib/tours";
import { ctx } from "@/lib/ui";

export const metadata: Metadata = {
  title: { default: "Firsthand: college transfers, and who says so", template: "%s | Firsthand" },
  description: "An independent demonstration of a college transfer service for football and men's basketball. Every fact shows who said it and since when.",
  robots: { index: false, follow: false },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0b2a20" };
export const dynamic = "force-dynamic";

export default async function Layout({ children }: { children: React.ReactNode }) {
  const c = await ctx();
  const paths = await tours(c);
  return (
    <html lang="en">
      <body>
        <Shell ui={{ sport: c.sport, world: c.world, law: c.law, program: c.program, day: c.day, date: nice(dayDate(c.day, c.sport)), last: LAST_DAY, realAsOf: REAL_AS_OF }}>
          {children}
          <Footer />
        </Shell>
        <Suspense><Tour paths={paths} /></Suspense>
      </body>
    </html>
  );
}
