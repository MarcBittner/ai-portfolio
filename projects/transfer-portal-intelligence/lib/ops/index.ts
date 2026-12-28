import type { Ctx } from "../ui";
import { shared } from "./shared";
import { coach } from "./coach";
import { gm } from "./gm";
import { agency } from "./agency";
import { player } from "./player";

export type Input = Record<string, unknown>;
/** One thing a visitor can do. Throw `new Refused("why, in plain words")` when it must not happen. */
export type Op = (c: Ctx, input: Input) => Promise<unknown>;
export class Refused extends Error {}
export const text = (v: unknown, max = 200) => String(v ?? "").trim().slice(0, max);
export const OPS: Record<string, Op> = { ...shared, ...coach, ...gm, ...agency, ...player };
