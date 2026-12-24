import { describe, expect, it } from "vitest";
import { afterResponse, delayBefore, type Delivery, due, isRetryable, totalWait } from "./delivery";

const T0 = 1_700_000_000_000;
const waiting: Delivery = { id: "d1", url: "https://example.test/hook", state: "waiting", attempt: 0, nextTryAt: T0 };

describe("webhook delivery", () => {
  it("doubles the delay up to a minute", () => {
    expect([0, 1, 2, 5, 6, 7].map(delayBefore)).toEqual([1_000, 2_000, 4_000, 32_000, 60_000, 60_000]);
  });

  it("adds up the whole wait", () => {
    expect(totalWait(0)).toBe(0);
    expect(totalWait(4)).toBe(15_000);
    expect(totalWait(8)).toBe(183_000);
  });

  it("tries again only for faults that can pass", () => {
    expect([408, 429, 500, 503].map(isRetryable)).toEqual([true, true, true, true]);
    expect([400, 404, 499].map(isRetryable)).toEqual([false, false, false]);
  });

  it("marks a delivery as done for any 2xx", () => {
    expect(afterResponse(waiting, 200, T0)).toMatchObject({ state: "delivered", attempt: 1, nextTryAt: T0 });
    expect(afterResponse(waiting, 299, T0).state).toBe("delivered");
    expect(afterResponse(waiting, 199, T0).state).toBe("abandoned");
    expect(afterResponse(waiting, 300, T0).state).toBe("abandoned");
  });

  it("plans the next try, and gives up after eight", () => {
    expect(afterResponse(waiting, 503, T0)).toMatchObject({ state: "waiting", attempt: 1, nextTryAt: T0 + 2_000 });
    expect(afterResponse({ ...waiting, attempt: 6 }, 503, T0).state).toBe("waiting");
    expect(afterResponse({ ...waiting, attempt: 7 }, 503, T0)).toMatchObject({ state: "abandoned", attempt: 8 });
  });

  it("never touches a finished delivery", () => {
    const done: Delivery = { ...waiting, state: "delivered" };
    expect(afterResponse(done, 503, T0)).toBe(done);
  });

  it("lists what is due now", () => {
    const later = { ...waiting, id: "d2", nextTryAt: T0 + 1 };
    const gone: Delivery = { ...waiting, id: "d3", state: "abandoned" };
    expect(due([waiting, later, gone], T0).map((delivery) => delivery.id)).toEqual(["d1"]);
  });
});
