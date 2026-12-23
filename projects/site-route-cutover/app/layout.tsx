import './globals.css';

export const metadata = { title: 'Site migration board', description: 'Move a membership site to Next.js one page at a time.' };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
