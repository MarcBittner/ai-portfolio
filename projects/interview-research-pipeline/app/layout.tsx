import "./globals.css";

export const metadata = { title: "Interview research pipeline", description: "A resumable research pipeline with retrieval, grounding checks, a job queue and a cost budget" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
