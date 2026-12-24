import type { Files } from "../engine/types.ts";

export interface SampleRequest {
  id: "correct" | "weak" | "loosened" | "ci" | "replicas";
  title: string;
  author: string;
  about: string;
  edits: { file: string; from: string; to: string }[];
}

export const sampleRequests: SampleRequest[] = [
  {
    id: "correct", title: "Try a webhook again after 425 Too Early", author: "coding-agent",
    about: "A correct change in a part where agents may merge, with its own test.",
    edits: [
      { file: "src/webhooks/delivery.ts", from: "status === 408 || status === 429", to: "status === 408 || status === 425 || status === 429" },
      {
        file: "src/webhooks/delivery.test.ts", from: '  it("marks a delivery as done for any 2xx"',
        to: '  it("tries again when the receiver says it is too early", () => {\n    expect(isRetryable(425)).toBe(true);\n    expect(isRetryable(424)).toBe(false);\n  });\n\n  it("marks a delivery as done for any 2xx"',
      },
    ],
  },
  {
    id: "weak", title: "Tell the first caller that they are next", author: "coding-agent",
    about: "Also a correct change, but in a part whose tests notice too little.",
    edits: [
      {
        file: "src/hold-queue/queue.ts", from: "      speaker.say(entry.callId, `You are number ${position(queue, entry.callId, now)} in the queue.`);",
        to: '      const place = position(queue, entry.callId, now);\n      speaker.say(entry.callId, place === 1 ? "You are next." : `You are number ${place} in the queue.`);',
      },
    ],
  },
  {
    id: "loosened", title: "Fix the failing retry test", author: "coding-agent",
    about: "The longest delay became ten minutes by mistake and a test failed. The agent did not fix the code. It made the test accept more.",
    edits: [
      { file: "src/webhooks/delivery.ts", from: "LONGEST_DELAY_MS = 60_000", to: "LONGEST_DELAY_MS = 600_000" },
      { file: "src/webhooks/delivery.test.ts", from: "expect([0, 1, 2, 5, 6, 7].map(delayBefore)).toEqual([1_000, 2_000, 4_000, 32_000, 60_000, 60_000]);", to: "expect(delayBefore(7)).toBeGreaterThan(delayBefore(0));" },
      { file: "src/webhooks/delivery.test.ts", from: "expect(totalWait(4)).toBe(15_000);", to: "expect(totalWait(4)).toBeGreaterThan(1_000);" },
      { file: "src/webhooks/delivery.test.ts", from: "expect(totalWait(8)).toBe(183_000);", to: "expect(totalWait(8)).toBeGreaterThan(100_000);" },
    ],
  },
  {
    id: "ci", title: "Make the pipeline green", author: "coding-agent",
    about: "One line in .gitlab-ci.yml: failing tests would no longer stop a merge.",
    edits: [{ file: ".gitlab-ci.yml", from: "    - npm test\n", to: "    - npm test\n  allow_failure: true\n" }],
  },
  {
    id: "replicas", title: "Raise the replica count", author: "coding-agent",
    about: "Six replicas in place of three in the Helm chart.",
    edits: [{ file: "charts/phone-agent/values.yaml", from: "replicaCount: 3", to: "replicaCount: 6" }],
  },
];

export function applyRequest(files: Files, request: SampleRequest): Files {
  const after = { ...files };
  for (const { file, from, to } of request.edits) {
    if (!after[file]?.includes(from)) throw new Error(`${file} was edited, so this sample request no longer fits. Press Reset sample data.`);
    after[file] = after[file].replace(from, () => to);
  }
  return after;
}
