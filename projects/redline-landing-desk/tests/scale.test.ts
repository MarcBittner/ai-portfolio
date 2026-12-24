import { describe, expect, it } from "vitest";
import { align } from "@/lib/engine/align";
import { evaluate, health } from "@/lib/engine/evaluate";
import { merge3 } from "@/lib/engine/diff";
import { parseContract } from "@/lib/engine/parse";
import { prepare } from "@/lib/engine/prepare";

const long = Array.from({ length: 40 }, (_, i) => `${i + 1}. Part ${i + 1}\n` + Array.from({ length: 12 }, (_, k) =>
  `${i + 1}.${k + 1} Under clause ${((i * 7 + k) % 40) + 1}.${(k % 12) + 1} party ${i} shall pay within thirty (30) days of item ${k * i} and keep the records that clause ${((i + 3) % 40) + 1} asks for.`).join("\n")).join("\n");

describe("a 520-clause contract", () => {
  it("is read, aligned with its next version and checked within three seconds", () => {
    const t = performance.now();
    const base = parseContract(long).doc;
    expect(base).toHaveLength(520);
    const now = align(base, parseContract(long.replaceAll("thirty (30)", "sixty (60)")).doc);
    expect(now.map((c) => c.id)).toEqual(base.map((c) => c.id));
    expect(health(now)).toEqual([]);
    for (let i = 1; i <= 20; i++) {
      const ops = prepare(base, 1, [{ kind: "replace", clause: `${i}.4`, find: "keep the records", replace: "keep copies of the records" }]);
      expect(evaluate({ ops, instruction: "", at: () => base, current: now }).status).toBe("confirm");
    }
    expect(performance.now() - t).toBeLessThan(3000);
  });
});

describe("text built to hurt", () => {
  it("does not stall the matching", () => {
    const t = performance.now();
    const words = (n: number, w: string) => Array.from({ length: n }, (_, i) => w + ((i * 7919) % 97)).join(" ");
    merge3(words(5000, "a"), words(5000, "b"), words(5000, "c"));
    for (const s of ["one hundred and ".repeat(6000), `clause ${"1, ".repeat(30000)}`, "(".repeat(50000), '"A'.repeat(30000), "Aa ".repeat(40000), "1.".repeat(50000)]) health(parseContract(`1. X\n1.1 ${s}`).doc);
    expect(performance.now() - t).toBeLessThan(6000);
  });
});
