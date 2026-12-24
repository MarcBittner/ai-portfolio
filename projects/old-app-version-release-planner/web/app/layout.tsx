import type { Metadata } from "next";
import "./style.css";

export const metadata: Metadata = {
  title: "Old App Version Release Planner",
  description: "Decide which releases may go out this week when phones still run old versions of the app.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
