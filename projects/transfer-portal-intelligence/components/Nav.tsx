"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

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
  const nav = useRef<HTMLElement>(null);
  // On a phone the menu scrolls sideways; keep the current screen's name in view.
  useEffect(() => {
    const on = nav.current?.querySelector<HTMLElement>(".on");
    if (on) nav.current!.scrollLeft = on.offsetLeft - (nav.current!.clientWidth - on.clientWidth) / 2;
  }, [p]);
  return (
    <nav ref={nav}>
      {screens.map(([href, label]) => (
        <Link key={href} href={href} className={(href === "/" ? p === "/" || p.startsWith("/athletes") : p.startsWith(href)) ? "on" : ""}>{label}</Link>
      ))}
    </nav>
  );
}
