import { transform } from "sucrase";
import type { Rule } from "./types";

export const MAX_CODE = 20_000;

/** Turns the text of a rule into a function. Types are removed, not checked. */
export function compileRule(code: string): Rule {
  if (code.length > MAX_CODE) throw new Error(`The rule is too long. The limit is ${MAX_CODE.toLocaleString("en-US")} characters.`);
  let plain: string;
  try {
    plain = transform(code, { transforms: ["typescript", "imports"], production: true }).code;
  } catch (e) {
    const m = /^(?:Error transforming [^:]*: )?(.*) \((\d+):(\d+)\)$/s.exec((e as Error).message);
    throw new Error(m ? `Line ${m[2]} cannot be read: ${m[1]}.` : `The code cannot be read: ${(e as Error).message}`);
  }
  const exports: Record<string, unknown> = {};
  const none = () => {
    throw new Error("the rule can import types only");
  };
  try {
    new Function("exports", "require", plain)(exports, none);
  } catch (e) {
    throw new Error(`The code cannot start: ${(e as Error).message}.`);
  }
  if (typeof exports.affected !== "function") throw new Error("The code must export a function named affected.");
  return exports.affected as Rule;
}
