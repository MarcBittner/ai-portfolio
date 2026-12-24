import type { Metadata, Viewport } from "next";
import "./style.css";

export const metadata: Metadata = {
  title: "Paid Request Recovery Desk",
  description: "Finds paid translation and interpreting requests that never became a project, and repairs them once.",
  icons: { icon: "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M1 8h5m4 0h5' stroke='%23b3261e' stroke-width='3'/%3E%3C/svg%3E" },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
