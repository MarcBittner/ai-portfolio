import "./globals.css";

export const metadata = { title: "Classroom AI cost router", description: "Cost, quality floor and budget control for classroom AI tools" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
