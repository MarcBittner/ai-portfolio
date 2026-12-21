"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

export const SCREENS: [string, string][] = [
  ["/", "Search"],
  ["/lists", "Smart lists"],
  ["/feed", "Activity feed"],
  ["/review", "Destinations review"],
];

export function Nav({ screens }: { screens: [string, string][] }) {
  const p = usePathname();
  return (
    <nav>
      {screens.map(([href, label]) => (
        <Link key={href} href={href} className={(href === "/" ? p === "/" || p.startsWith("/athletes") : p.startsWith(href)) ? "on" : ""}>{label}</Link>
      ))}
    </nav>
  );
}
