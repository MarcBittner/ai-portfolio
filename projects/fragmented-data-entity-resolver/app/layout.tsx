import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Nav } from "@/components/Nav";

export const metadata: Metadata = {
  title: "Fragmented-data entity resolver (synthetic demo)",
  description: "Links college transfer portal entries to the rosters they landed on, and customer records across a CRM, billing and support, with rules, an AI-triaged review queue, an audit log and accuracy against a hidden answer key.",
  icons: { icon: "data:," },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <header className="top">
          <div className="in">
            <span className="brand">Entity Resolver</span>
            <Nav />
          </div>
        </header>
        <main>{children}</main>
        <footer>
          Independent demo by Marc Bittner. Synthetic data.
          <div>All athletes, schools, customers and addresses are invented. Built with Next.js, Tailwind CSS and a self-hosted Supabase stack (Postgres, Auth, row-level security) running on our own server, not Supabase&apos;s hosted service. Each visitor is an anonymous Supabase user and sees only their own decisions.</div>
          <div className="free-model-note">AI answers in this demo come from Claude. If it is busy or its limit is reached, a shared free-model gateway answers instead, and if that is unavailable too, the page shows its built-in rule-based answer. Each answer is labelled with the one that produced it.</div>
        </footer>
      </body>
    </html>
  );
}
