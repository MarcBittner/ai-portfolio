import { describe, expect, it } from "vitest";
import { plugin, runLua } from "./lua";

const CJSON = `package.loaded["cjson.safe"] = { decode = function() return nil end, encode = function() return "" end }`;

function assign(member: string, percent: number, slot: number) {
  return runLua(`
    local sent = {}
    ngx = { crc32_short = function() return ${slot} end }
    kong = {
      request = { get_header = function() return "${member}" end },
      service = { request = { set_header = function(k, v) sent[k] = v end } },
      response = { set_header = function() end },
      ctx = { shared = {} },
    }
    local h = (function() ${plugin("member-experiment")} end)()
    h:access({ experiment = "addon-picks", percent_b = ${percent} })
    return sent["x-experiment-variant"]
  `);
}

function redact(text: string) {
  return runLua(`${CJSON}
    local h = (function() ${plugin("prompt-guard")} end)()
    local out, hits = h.redact([==[${text}]==])
    return hits .. "|" .. out
  `);
}

describe("member-experiment plugin", () => {
  it("splits on the configured percentage", () => {
    expect(assign("m-1", 50, 49)).toBe("B");
    expect(assign("m-1", 50, 50)).toBe("A");
    expect(assign("m-1", 0, 0)).toBe("A");
  });
});

describe("prompt-guard plugin", () => {
  it("removes email, card and phone", () => {
    expect(redact("jo@example.com 4111 1111 1111 1111 call 415-555-0142.")).toBe("3|[email] [card number] call [phone].");
  });
  it("keeps ordinary numbers", () => {
    expect(redact("box of 5 items for $32 in 2026")).toBe("0|box of 5 items for $32 in 2026");
  });
});
