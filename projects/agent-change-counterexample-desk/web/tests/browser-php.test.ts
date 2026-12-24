import { readFileSync } from "node:fs";
import { dependencyFilename } from "php-loader";
import { expect, test } from "vitest";
import { startPhp } from "../engine/php";
import { generate } from "../lib/generate";
import { phpFiles } from "../scripts/php-files.mjs";
import { native, sample } from "./native";

Object.assign(globalThis, { self: globalThis, location: { href: "http://localhost/" } });
const run = await startPhp(await WebAssembly.compile(readFileSync(dependencyFilename)), phpFiles());

test("PHP in the browser build answers exactly like PHP on the command line", async () => {
  const cases = generate(3, 40);
  for (const attempt of [1, 2, 3]) {
    const { traces } = await run({ code: sample(attempt), tests: "", payload: { mode: "cases", cases } });
    expect(traces).toEqual(await native.runCases(sample(attempt), cases));
    const tests = await run({ code: sample(attempt), tests: sample(attempt, "OrderHistoryTest"), payload: { mode: "tests" } });
    expect(tests).toEqual(await native.runTests(sample(attempt), sample(attempt, "OrderHistoryTest")));
  }
});

test("a change that dies gives a reason, and the next one runs", async () => {
  const payload = { mode: "cases", cases: generate(1, 1) };
  expect(await run({ code: "<?php class {", tests: "", payload })).toMatchObject({ stopped: { line: 1 } });
  const greedy = sample(3).replace("$total = 0;", "$total = 0; $x = []; while (true) { $x[] = str_repeat('x', 100000); }");
  expect(await run({ code: greedy, tests: "", payload })).toMatchObject({ stopped: { message: expect.stringContaining("memory") } });
  expect(await run({ code: sample(3), tests: "", payload })).toHaveProperty("traces");
});
