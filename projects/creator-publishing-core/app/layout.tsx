import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "Creator publishing core",
  description:
    "Shared core for a creator social publishing workspace: auth, permissions, plan entitlements and billing, notifications, a retrying publish pipeline, and one vertical slice from Drizzle schema and GraphQL resolvers to React 19 web and a React Native screen.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
