import type { ReactNode } from "react";
import "./globals.css";

export const metadata = { title: "Apprenticeship contract filing desk", description: "What happens when filing a contract fails halfway" };
export const viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
