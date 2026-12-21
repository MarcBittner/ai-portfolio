"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

export const SCREENS: [string, string][] = [
  ["/", "Search"],
  ["/lists", "Smart lists"],
  ["/teams", "Team pages"],
  ["/feed", "Activity feed"],
  ["/review", "Destinations review"],
  ["/insights", "Insights"],
  ["/pipeline", "Data pipeline"],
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
