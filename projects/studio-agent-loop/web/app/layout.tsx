import "./globals.css";
import type { ReactNode } from "react";

export const metadata = { title: "Studio agent loop", description: "Agent changes, guardrails, evals and estimates for a studio with several clients. All data is invented." };
export const viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
