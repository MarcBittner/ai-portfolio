export interface Sample {
  id: string;
  title: string;
  text: string;
  note: string;
}

export const SAMPLES: Sample[] = [
  {
    id: "full",
    title: "1. Free family video calls (fully specified)",
    note: "Every rule is stated. All six attack scenarios should be ENFORCED.",
    text:
      "Families get free video calls: the cost of a call is paid from the program budget and is never billed to the family. A call can only start in an approved slot. A family's free minutes can never go below zero. Calls to a blocked contact are rejected. A call may not run longer than the booked slot. Retrying a connect request with the same key must not create two calls.",
  },
  {
    id: "booking",
    title: "2. Online call booking (silent on blocks, length and retries)",
    note: "Three rules are missing. Their attack scenarios succeed: that is the gap list to take back to the product owner.",
    text:
      "Families book video calls online. Calls are free of charge to the family. A call starts once the facility has an approved slot for it. Each family has a monthly allowance of minutes that cannot go below zero. Families can add any contact they like.",
  },
  {
    id: "paraphrase",
    title: "3. Same intent, plain wording",
    note: "The keyword baseline misses all of it. A model tier proposes the rules; you tick what you accept.",
    text:
      "Nobody on a family's side ever sees a bill; the program covers the cost. Nothing connects until the facility has said yes to the time. A family can't talk beyond the minutes it was given. People the facility has ruled out can't be reached. If a session runs past the time it was booked for, it ends. If the app resends a request after a dropped connection, only one call happens.",
  },
];
