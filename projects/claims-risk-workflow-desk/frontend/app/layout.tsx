import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Claims Risk Workflow Desk",
  description:
    "Score incoming P&C claims, read unstructured notes with a model whose quotes are checked against the note, and run long claim-feed integrations asynchronously.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
