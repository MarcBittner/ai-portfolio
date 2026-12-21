import { fixed, roundHalfEven } from "../lib/engine/round";

describe("rounding", () => {
  it("rounds exact ties to even where toFixed rounds them up", () => {
    expect(roundHalfEven(0.125, 2)).toBe(0.12);
    expect(roundHalfEven(0.375, 2)).toBe(0.38);
    expect(roundHalfEven(0.0625, 3)).toBe(0.062);
    expect(roundHalfEven(0.84375, 4)).toBe(0.8438);
  });
  it("leaves values that are not ties alone", () => {
    expect(roundHalfEven(0.9375, 4)).toBe(0.9375);
    expect(roundHalfEven(2 / 3, 3)).toBe(0.667);
  });
  it("formats to a fixed number of digits", () => {
    expect(fixed(0.125, 2)).toBe("0.12");
    expect(fixed(1, 3)).toBe("1.000");
  });
});
