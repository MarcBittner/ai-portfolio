import Link from "next/link";

export default function NotFound() {
  return (
    <main className="wait">
      <h1>There is no page here</h1>
      <p><Link href="/">Go to the sample matter</Link></p>
    </main>
  );
}
