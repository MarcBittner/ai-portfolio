import type { Metadata, Viewport } from 'next';
import Link from 'next/link';
import './globals.css';

export const metadata: Metadata = {
  title: 'Campsite cancellation alerts',
  description: 'One feature on the web and in a React Native app. Invented data.',
};
export const viewport: Viewport = { width: 'device-width', initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header>
          <strong>Campsite cancellation alerts</strong>
          <nav>
            <Link href="/">Search and alerts</Link>
            <Link href="/field-report">Field report</Link>
            <Link href="/plan">Build plan</Link>
          </nav>
        </header>
        <main>{children}</main>
        <footer>All campgrounds, campers and bookings are invented. Nothing is really booked.</footer>
      </body>
    </html>
  );
}
