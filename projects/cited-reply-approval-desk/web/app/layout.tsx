import "./globals.css";
import type { Metadata, Viewport } from "next";

export const metadata: Metadata = { title: "Checked replies: a support desk demo" };
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
