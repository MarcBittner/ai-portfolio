import "./globals.css";

export const metadata = { title: "Classroom AI cost router", description: "Cost, quality floor and budget control for classroom AI tools" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        {children}
        <p className="free-model-note" style={{ maxWidth: 960, margin: "24px auto", padding: "0 16px", fontSize: 12, lineHeight: 1.5, opacity: 0.75, textAlign: "center" }}>AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
      </body>
    </html>
  );
}
