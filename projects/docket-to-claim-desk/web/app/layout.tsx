import type { ReactNode } from "react";
import "./globals.css";

export const metadata = { title: "Docket to claim desk", description: "Turn a month of field dockets into a progress claim and a pay sheet. Made-up data." };
export const viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="icon" href="data:," />
      </head>
      <body>{children}</body>
    </html>
  );
}
