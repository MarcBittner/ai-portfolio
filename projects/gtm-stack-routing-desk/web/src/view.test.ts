import { describe, expect, it } from "vitest";

import type { Lead, Tool } from "./types";
import { byMoney, usd, worstFirst } from "./view";

describe("view", () => {
  it("formats money", () => expect(usd(28800)).toBe("$28,800"));
  it("lists dropped tools first, soonest renewal first", () => {
    const t = (name: string, verdict: string, renews_in: number) => ({ name, verdict, renews_in }) as Tool;
    expect(byMoney([t("a", "Keep", 1), t("b", "Cut", 90), t("c", "Consolidate", 30)]).map((x) => x.name)).toEqual(["c", "b", "a"]);
  });
  it("filters to missed leads, tier 1 first", () => {
    const l = (id: string, tier: number, hours: number, met: boolean) => ({ id, tier, hours, met }) as Lead;
    expect(worstFirst([l("x", 2, 9, false), l("y", 1, 2, false), l("z", 1, 1, true)], true).map((v) => v.id)).toEqual(["y", "x"]);
  });
});
