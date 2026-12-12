import * as gates from "./gates.js";
import { merge, risks, type Intent } from "./intent.js";
import { render } from "./pulumi.js";
import { reviewAll } from "./review.js";

export function plan(intent: Intent, text: string) {
  const files = render(intent);
  const review = reviewAll(files, intent);
  return { files, review, gates: gates.evaluate(intent, risks(text), review), estimate: gates.estimate(intent) };
}

export const planFromText = (text: string) => plan(merge(text, {}).intent, text);
