import '@fontsource-variable/jetbrains-mono';
import '@fontsource-variable/schibsted-grotesk';
import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import './globals.css';

export const metadata: Metadata = {
  title: 'Agent change replay bench',
  description: 'Replays a change written by a coding agent through its Next.js page, page cache, GraphQL and PHP, and says whether it can be merged.',
  icons: { icon: 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><rect width="16" height="16" rx="3" fill="%2312232e"/><path d="M4 5h8M4 8h5M4 11h8" stroke="%23fff" stroke-width="1.6"/></svg>' },
};
export const viewport: Viewport = { width: 'device-width', initialScale: 1 };

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
