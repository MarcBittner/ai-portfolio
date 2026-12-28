import { cookies } from "next/headers";
import { setCalendar } from "./calendar";
import { view } from "./view";

export type SportKey = "football" | "basketball";
export type World = "real" | "sample";
export interface Ui { sport: SportKey; world: World; law: "unsigned" | "signed"; program: string }
export interface Ctx extends Ui { vid: string; day: number }
export const UI_COOKIE = "fh_ui";
export const UI_DEFAULT: Ui = { sport: "football", world: "real", law: "unsigned", program: "" };

export function parseUi(raw: string | undefined): Ui {
  const u = new URLSearchParams(raw ?? "");
  return {
    sport: u.get("sport") === "basketball" ? "basketball" : "football",
    world: u.get("world") === "sample" ? "sample" : "real",
    law: u.get("law") === "signed" ? "signed" : "unsigned",
    program: /^(fb|mb):\d{1,9}$/.test(u.get("program") ?? "") ? u.get("program")! : "",
  };
}
export async function ui(): Promise<Ui> {
  return parseUi((await cookies()).get(UI_COOKIE)?.value);
}
/** Everything a screen needs to know about its visitor: who, which day of the sample season, sport, world, law switch. */
export async function ctx(): Promise<Ctx> {
  const [u, v] = await Promise.all([ui(), view()]);
  setCalendar(u.sport);
  return { ...u, ...v };
}
export const sampleSport = (s: SportKey) => (s === "basketball" ? "Basketball" : "Football");
/** Player ids carry a colon for real players (fb:123); addresses use a dash. */
export const playerHref = (id: string) => `/players/${id.replace(":", "-")}`;
export const teamHref = (id: string) => `/coach/teams/${id.replace(":", "-")}`;
export const idFromSlug = (slug: string) => decodeURIComponent(slug).replace(/^(fb|mb)-/, "$1:");
export const isReal = (id: string) => /^(fb|mb):/.test(id);
