export interface TourStep {
  title: string;
  text: string;
  button: string | null;
  place: string; // id of the part of the page this step is about
  shows: string; // id of the part where the result of the button appears
}

export const FIRST_RULE = "parent-yes-first";
export const RACE_RULE = "one-code-one-use";
export const WRONG_FIX = "code-used-twice.check-twice";
export const RIGHT_FIX = "code-used-twice.closed";

export const TOUR: TourStep[] = [
  { title: "Attack the new release", button: "Attack release 2.7", place: "attack", shows: `card-${FIRST_RULE}`,
    text: "The first card appears within seconds. A yes for Child A opened chat for Child B, with four valid calls." },
  { title: "See it happen, call by call", button: "Run it again, step by step", place: `card-${FIRST_RULE}`, shows: `replay-${FIRST_RULE}`,
    text: "Every call is sent now, to a new copy of the same release. The last read shows open chat on. The event list of Child B shows no yes." },
  { title: "Take the test home", button: "Copy as Go test", place: `card-${FIRST_RULE}`, shows: `code-${FIRST_RULE}`,
    text: "This test fails on release 2.7. It would have stopped the release." },
  { title: "Try a fix that looks right", button: "Check the code twice", place: `card-${RACE_RULE}`, shows: `fix-${WRONG_FIX}`,
    text: "Two calls use one code at the same moment. This fix reads the code a second time. It takes about half a minute to see that the rule still breaks." },
  { title: "Try the fix that holds", button: "Lock the row", place: `card-${RACE_RULE}`, shows: `fix-${RIGHT_FIX}`,
    text: "The proof is gone, the whole search finds no other way to break this rule, and a parent can still say yes." },
  { title: "Plant a hole yourself", button: null, place: "plant", shows: "plant",
    text: "Tick any of the eight holes and press Attack. The attacker is not told which one. The time to find it is shown." },
  { title: "Attack the old release", button: "Attack release 2.6", place: "attack", shows: "attack",
    text: "Nothing is found in this budget. What was not covered comes first in the result." },
];
