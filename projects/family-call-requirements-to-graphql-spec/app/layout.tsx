import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "Family call requirements to GraphQL spec",
  description: "Requirement text in; checked rules, a generated GraphQL schema and attack scenarios out.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
