import "@fontsource-variable/public-sans";
import "@fontsource-variable/source-serif-4";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Redline landing desk",
  description: "Checks contract redlines against the version they land on, not the one they were drafted on.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
