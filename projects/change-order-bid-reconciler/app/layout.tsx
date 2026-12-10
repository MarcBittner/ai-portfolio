import "./globals.css";

export const metadata = {
  title: "Change orders against the bid",
  description: "Turn a field note into a priced change order and see which bid lines have overrun.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
