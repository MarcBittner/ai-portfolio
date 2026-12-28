import Link from "@/components/Link";
export function Footer() {
  return (
    <footer className="mx-auto mt-10 max-w-page border-t border-line px-4 py-6 pb-24 text-[13.5px] text-muted">
      <p>An independent demonstration. <b>Real, public:</b> players, schools, statistics and portal entries, each with its source and date. <b>Invented:</b> every player marked as invented, with his agent, health, classes, pay and messages. <Link href="/data">Where the data comes from</Link></p>
      <p className="mt-1.5">Not connected with the NCAA, any school or any service. Nothing here says that a player may play or whom a school may contact.</p>
    </footer>
  );
}
