import type { Claim, Run } from "./api";

export const timesPaid = (n: number) => (n === 0 ? "not at all" : n === 1 ? "once" : n === 2 ? "twice" : `${n} times`);

export function headline(run: Run): string {
  const { plain, guarded } = run;
  if (guarded.faults.length) return "This design failed the attack. Its faults are listed below.";
  if (plain.paid_times > 1) return `Read-then-pay code paid one check ${timesPaid(plain.paid_times)}. This design paid it ${timesPaid(guarded.paid_times)}.`;
  if (plain.faults.length) return "Read-then-pay code let the money leave after a void. This design let only one of the two happen.";
  return "Both paid it once this time. Run it again, races do not always show.";
}

/** What to say when a payment that was open has ended while nobody pressed anything. Null while it is still open. */
export function found(held: Pick<Claim, "state"> | null): string | null {
  if (!held) return "The recovery job asked the bank. It refused, so the check is free.";
  return held.state === "done" ? "The recovery job asked the bank. It has paid, and the books are written." : null;
}
