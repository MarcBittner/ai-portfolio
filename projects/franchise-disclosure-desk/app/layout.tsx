import Link from "next/link";
import "./globals.css";
import { resetData } from "./actions";

export const metadata = {
  title: "Franchise disclosure desk",
  description: "One franchise disclosure document. Brand, counsel and candidate each read only their own slice, enforced by Postgres row-level security.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header>
          <strong>Franchise disclosure desk</strong>
          <nav>
            <Link href="/">Documents</Link>
            <Link href="/onboarding">Add a brand</Link>
            <Link href="/activation">Activation</Link>
          </nav>
          <form action={resetData}><button className="quiet">Reset sample data</button></form>
        </header>
        <main>{children}</main>
        <footer>Invented brands, people and terms. Not legal advice.</footer>
      </body>
    </html>
  );
}
