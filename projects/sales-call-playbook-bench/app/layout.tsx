import type { ReactNode } from "react";
import "./globals.css";

export const metadata = { title: "Sales call playbook bench", description: "Set what a sales voice agent may say, test it on callers, and check a transcript." };
export const viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
