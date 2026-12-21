import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Bronze-silver-gold merge and sync dashboard",
  description: "Idempotent MERGE loads from source exports through bronze, silver and gold, synced to a read-only read model and served by typed tRPC.",
  icons: { icon: "data:," },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
