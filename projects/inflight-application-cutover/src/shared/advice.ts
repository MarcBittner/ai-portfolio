import { carry } from "./carry";
import { addDays, daysBetween, showDate } from "./dates";
import { checkedFacts, isTask, newItems, oldItems, oldTotal, personFacts } from "./items";
import type { OldApplication } from "./model";
import { TODAY, type Partner } from "./partners";

export type Verdict = "MOVE" | "FINISH" | "HOLD";
export interface Advice {
  verdict: Verdict;
  reason: string;
  leftOld: number;
  leftNew: number | null;
  /** Things the customer has to do only because of the move. */
  extra: number;
  doneBy: string | null;
}

export const AWAY_DAYS = 14;
export const SPARE_DAYS = 2;

const things = (count: number) => (count === 1 ? "1 thing" : `${count} things`);

export function advise(old: OldApplication, partner: Partner, closes: string): Advice {
  const before = oldItems(old).filter(isTask);
  const leftOld = before.length;
  if (old.entity_type === "TRUST")
    return { verdict: "HOLD", reason: "The new API has no trusts. The API team has to add one, or this customer needs another way in.", leftOld, leftNew: null, extra: 0, doneBy: null };

  const after = newItems(carry(old, partner).app, partner).filter(isTask);
  const leftNew = after.length;
  const extra = after.filter((item) => !before.some((each) => each.id === item.id)).length;
  const pace = Math.max(1, daysBetween(old.started_on, old.last_active_on)) / Math.max(1, oldTotal(old) - oldItems(old).length);
  const doneBy = addDays(TODAY, Math.ceil(pace * leftOld));
  const result = (verdict: Verdict, reason: string): Advice => ({ verdict, reason, leftOld, leftNew, extra, doneBy });

  if (old.status === "SUBMITTED") return result("FINISH", "Already submitted and in review. A move would start the review again.");
  const declined = old.people.find((person) => person.check?.status === "DECLINED");
  if (declined) return result("HOLD", `The check on ${declined.full_name} was declined. A person decides first: a move must not hand out a second try.`);
  const mismatch = old.people.find(
    (person) => (person.is_owner || person.is_signer) && person.check && checkedFacts(person.check) !== personFacts(person),
  );
  if (mismatch) {
    const what = mismatch.check!.checked_name === mismatch.full_name ? "details that changed since" : `the name ${mismatch.check!.checked_name}`;
    return result("MOVE", `The old form would open this account on a check run on ${what}. The new one checks ${mismatch.full_name} again.`);
  }
  if (leftNew <= leftOld) return result("MOVE", "No more to do on the new form than on the old one.");
  const away = daysBetween(old.last_active_on, TODAY);
  if (away > AWAY_DAYS) return result("MOVE", `Not seen for ${away} days, so do not count on them finishing before the old form closes.`);
  if (doneBy > addDays(closes, -SPARE_DAYS))
    return result(
      "MOVE",
      `At their pace the old form takes until ${showDate(doneBy)}. ${
        doneBy > closes ? "That is too late: it closes" : `That leaves less than ${SPARE_DAYS} days before it closes on`
      } ${showDate(closes)}.`,
    );
  return result(
    "FINISH",
    leftOld === 0
      ? `Only the submit button is left. Moving would ask for ${things(leftNew)} more.`
      : `${things(leftOld)} left, done by about ${showDate(doneBy)} at their pace. Moving would make it ${leftNew}.`,
  );
}
