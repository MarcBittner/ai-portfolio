import Link from "next/link";

const pages = ["calendar", "customers", "invoices", "settings"];

export function NavBar() {
  return (
    <nav>
      {pages.map((page) => (
        <Link key={page} href={`/${page}`}>
          {page}
        </Link>
      ))}
    </nav>
  );
}
