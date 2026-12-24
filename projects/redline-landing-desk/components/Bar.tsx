import Link from "next/link";
import type { ReactNode } from "react";

export function Bar({ here, children }: { here: "desk" | "own"; children?: ReactNode }) {
  return (
    <header className="bar">
      <strong>Redline landing desk</strong>
      <nav aria-label="Screens">
        <Link href="/" aria-current={here === "desk" ? "page" : undefined}>Sample matter</Link>
        <Link href="/check" aria-current={here === "own" ? "page" : undefined}>Check your own contract</Link>
      </nav>
      <div className="bar-end">{children}</div>
    </header>
  );
}
