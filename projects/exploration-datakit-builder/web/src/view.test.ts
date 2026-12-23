import { describe, expect, it } from "vitest";
import { colour, projector, queryString } from "./view";

const holes = [
  { hole_id: "a", prospect: "p", easting: 100, northing: 100 },
  { hole_id: "b", prospect: "p", easting: 500, northing: 300 },
];

describe("map and filter", () => {
  it("round trips a map point", () => {
    const p = projector(holes, 600, 400);
    expect(p.easting(p.x(500))).toBe(500);
    expect(p.northing(p.y(300))).toBe(300);
    expect(p.y(300)).toBeLessThan(p.y(100));
  });
  it("leaves out empty filter fields", () => {
    expect(queryString({ element: "cu", prospect: "", min_pct: 1 })).toBe("element=cu&min_pct=1");
  });
  it("greys a hole with no match", () => {
    expect(colour(undefined)).not.toBe(colour(2.5));
  });
});
