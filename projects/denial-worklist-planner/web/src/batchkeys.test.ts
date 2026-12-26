import { describe, expect, it } from "vitest";

import { batchKeys } from "./batchkeys";

/** A counter stands in for the clock so two keys made in the same millisecond still differ. */
const counter = () => {
  let n = 0;
  return () => ++n;
};

describe("the key that stops a batch going out twice", () => {
  it("gives both presses one key while the first is still in flight", () => {
    const keys = batchKeys(counter());
    expect(keys.take("1:CO-16 N290")).toBe(keys.take("1:CO-16 N290"));
  });

  it("gives a new key once the attempt has answered", () => {
    const keys = batchKeys(counter());
    const first = keys.take("1:CO-16 N290");
    keys.done("1:CO-16 N290");
    expect(keys.take("1:CO-16 N290")).not.toBe(first);
  });

  it("keeps one batch's key out of another's", () => {
    const keys = batchKeys(counter());
    expect(keys.take("1:CO-16 N290")).not.toBe(keys.take("2:CO-16 N290"));
  });

  it("forgets every key when the sample data is rebuilt", () => {
    const keys = batchKeys(counter());
    const first = keys.take("1:CO-16 N290");
    keys.clear();
    expect(keys.take("1:CO-16 N290")).not.toBe(first);
  });
});
