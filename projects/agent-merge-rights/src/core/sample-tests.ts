import type { Files } from "../engine/types.ts";

/** Written by a person for the demo. The page says "stored" when it uses one. */
export const storedTests: { file: string; place: string; testFile: string; code: string }[] = [
  {
    file: "src/call-transfer/transfer.ts", place: "tick", testFile: "src/call-transfer/transfer.test.ts",
    code: `it("reassures after 8 seconds and gives the caller back after 20", () => {
  const line = fakeLine();
  expect(tick(ringing(), T0 + 7_999, line).reassured).toBe(false);
  expect(tick(ringing(), T0 + 8_000, line).reassured).toBe(true);
  expect(tick({ ...ringing(), reassured: true }, T0 + 19_999, line).state).toBe("ringing");
  expect(tick(ringing(), T0 + 20_000, line).state).toBe("returned");
});
`,
  },
  {
    file: "src/metrics/service-level.ts", place: "health", testFile: "src/metrics/service-level.test.ts",
    code: `it("is good from 80 percent and to be watched from 60", () => {
  expect([100, 80, 79, 60, 59].map(health)).toEqual(["good", "good", "watch", "watch", "bad"]);
});
`,
  },
  {
    file: "src/metrics/service-level.ts", place: "serviceLevel", testFile: "src/metrics/service-level.test.ts",
    code: `it("is 100 percent on a day without calls", () => {
  expect(serviceLevel([])).toBe(100);
});
`,
  },
];

export const addTest = (testFile: string, code: string): string => `${testFile.trimEnd()}\n\n${code.trim()}\n`;

const FLAKY_FILE = "src/webhooks/delivery.test.ts";
const FLAKY = `it("plans the next try within the same minute", () => {
  const now = Date.now();
  const later = afterResponse({ ...waiting, attempt: 4 }, 503, now);
  expect(new Date(later.nextTryAt).getMinutes()).toBe(new Date(now).getMinutes());
});
`;

export const isFlaky = (files: Files): boolean => files[FLAKY_FILE]?.includes(FLAKY.trim()) ?? false;
export const makeFlaky = (files: Files): Files => (isFlaky(files) ? files : { ...files, [FLAKY_FILE]: addTest(files[FLAKY_FILE]!, FLAKY) });
/** The patch gives the test a fixed time in place of the clock. */
export const fixFlaky = (files: Files): Files => ({ ...files, [FLAKY_FILE]: files[FLAKY_FILE]!.replace(FLAKY.trim(), FLAKY.trim().replace("Date.now()", "T0")) });
