import type { Metadata } from "next";
import "./style.css";

export const metadata: Metadata = {
  title: "Digital insomnia therapy program",
  description: "A six-week CBT for insomnia program: patient session, outcomes, partner report and access health.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
