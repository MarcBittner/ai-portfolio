import { describe, expect, it } from "vitest";
import { checkAnswer, readByRule } from "../server/reading";
import { SAMPLE } from "../server/sample";

const { request } = SAMPLE;

describe("the check of a model's answer", () => {
  it("takes what stands in the request", () => {
    expect(checkAnswer('Sure! {"phone": "414-555-0142"}', request)).toEqual({ phone: "414-555-0142" });
  });
  it.each([
    ['{"phone": "414-555-0143"}', "does not stand"],
    ['{"phone": "555-014"}', "does not stand"],
    ['{"price": "24"}', "no field"],
    ['{"phone": 4145550142}', "not a short text"],
    ["{}", "no change"],
    ['{"phone": "414-5', "complete JSON"],
    ["", "complete JSON"],
    ["[1]", "complete JSON"],
  ])("refuses %s", (answer, why) => {
    expect(() => checkAnswer(answer, request)).toThrow(why);
  });
});

describe("the reading by rule", () => {
  it("reads the sample", () => {
    expect(readByRule(request)).toEqual(SAMPLE.changes);
  });
  it.each([
    ["We are now open Mon-Fri 8am to 6pm.", { hours: "Mon-Fri 8am to 6pm" }],
    ["New site: www.elmdental.example, call (262) 555-0190", { website: "www.elmdental.example", phone: "(262) 555-0190" }],
    ["Write to me at dana@corneroven.example please", {}],
    ["Hello there", {}],
    ["Please change our phone from 414-555-0117 to 414-555-0142.", { phone: "414-555-0142" }],
    ["Our old number 414-555-0117 is gone, call 414-555-0142.", { phone: "414-555-0142" }],
    ["Use 414-555-0142 instead of 414-555-0117", { phone: "414-555-0142" }],
    ["Our website moved from www.a.example to www.b.example", { website: "www.b.example" }],
    ["Mail me at dana@x.com. Our site is now www.new.example", { website: "www.new.example" }],
    ["Our hours are 9:00-17:00", { hours: "9:00-17:00" }],
    ["We are open 9am\u20135pm", { hours: "9am\u20135pm" }],
  ])("reads %s", (text, want) => {
    expect(readByRule(text)).toEqual(want);
  });
});
