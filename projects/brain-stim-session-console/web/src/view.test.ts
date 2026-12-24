import { describe, expect, it } from "vitest";
import { points, position } from "./view";

describe("view", () => {
  it("grades the coil position", () => {
    expect(position(1, 0)).toBe("good");
    expect(position(4, 0)).toBe("warn");
    expect(position(1, 7)).toBe("warn");
    expect(position(5.1, 0)).toBe("bad");
  });
  it("plots only sessions with a score", () => {
    const got = points([{ number: 1, phq9: 27 }, { number: 2, phq9: null }, { number: 36, phq9: 0 }], 36, 350, 100);
    expect(got.map((p) => [p.x, p.y])).toEqual([[0, 0], [350, 100]]);
  });
});
