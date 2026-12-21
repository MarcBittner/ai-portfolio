"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

export const SCREENS: [string, string][] = [
  ["/", "College transfers"],
  ["/customer", "Customer records"],
];

export function Nav() {
  const p = usePathname();
  return (
    <nav>
      {SCREENS.map(([href, label]) => (
        <Link key={href} href={href} className={(href === "/" ? p !== "/customer" : p.startsWith(href)) ? "on" : ""}>{label}</Link>
      ))}
    </nav>
  );
}
