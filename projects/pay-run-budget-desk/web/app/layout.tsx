import "./globals.css";
import type { Metadata, Viewport } from "next";

export const metadata: Metadata = { title: "Large-client budget check: a payroll performance demo" };
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
