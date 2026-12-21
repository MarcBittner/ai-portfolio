import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Collector-vehicle insurance: quote, application and purchase",
  description: "Customer-facing quote, application and purchase flow for collector-vehicle insurance in Next.js, React and TypeScript, over REST and GraphQL APIs, with a simulated OIDC sign-in, a change-readiness gate and a team capacity plan.",
  icons: { icon: "data:," },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
