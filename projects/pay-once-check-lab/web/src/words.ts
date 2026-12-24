import type { Run } from "./api";

export const timesPaid = (n: number) => (n === 0 ? "not at all" : n === 1 ? "once" : n === 2 ? "twice" : `${n} times`);

export function headline(run: Run): string {
  const { plain, guarded } = run;
  if (guarded.faults.length) return "This design failed the attack. Its faults are listed below.";
  if (plain.paid_times > 1) return `The usual code paid one check ${timesPaid(plain.paid_times)}. This design paid it ${timesPaid(guarded.paid_times)}.`;
  if (plain.faults.length) return "The usual code let the money leave after a void. This design let only one of the two happen.";
  return "Both paid it once this time. Run it again, races do not always show.";
}
