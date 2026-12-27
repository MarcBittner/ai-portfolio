import { expect, test } from "vitest";
import type { Answer, Need } from "./types.ts";
import { closing, early, folded, headline, pieces, runbook, sayTime, share } from "./words.ts";

const need = (id: string, state: Need["state"]) => ({ id, state, total: 28232, open: state === "part" ? 400 : 0 }) as Need;
const answer = (needs: Need[], doors: object[] = []) => ({ needs, doors }) as unknown as Answer;

test("the headline names what hangs", () => {
  expect(headline(answer([need("srun-login", "part"), need("srun-node", "closed"), need("mpi-data", "part")]))).toBe("These firewall rules would hang srun and Open MPI.");
  expect(headline(answer([need("dbd-login", "closed")]))).toContain("stop 1 connection ");
  expect(headline(answer([need("srun-login", "open")], [{ strangers: 4 }]))).toContain("strangers");
  expect(headline(answer([need("srun-login", "open")]))).toContain("hold");
});

test("ports, shares and times", () => {
  expect(pieces("22, 32768-60000")).toEqual([{ lo: 22, hi: 22 }, { lo: 32768, hi: 60000 }]);
  expect(share(need("srun-login", "part"))).toBe("400 of 28,232 ports open");
  expect(sayTime("2027-01-14T06:30:00")).toBe("Thu 14 Jan, 06:30");
});

test("host names fold into the form the cluster tools read", () => {
  expect(folded(["ctl1", "login1", "cn007", "cn008", "cn012"])).toBe("ctl1,login1,cn[007-008],cn012");
  expect(folded(["n9", "n10"])).toBe("n9,n10");
  expect(folded(["gateway"])).toBe("gateway");
});

const groups = [{ hosts: ["ctl1"], at: null, job: null, name: null }, { hosts: ["cn001"], at: "2027-01-14T06:30:00", job: "7", name: "a" }, { hosts: ["cn002"], at: null, job: "8", name: "b" }];

test("ranges that are already set may be newer than the running jobs", () => {
  const all = [{ file: "slurm.conf", lines: ["a"] }, { file: "openmpi-mca-params.conf", lines: ["a", "b", "c"] }];
  expect(early({ added: all } as unknown as Answer)).toBe(false);
  expect(early({ added: all.slice(1) } as unknown as Answer)).toBe(true);
  expect(early({ added: [] } as unknown as Answer)).toBe(true);
  const text = runbook({ added: all, rollout: { hosts: [] } } as unknown as Answer);
  expect(text).toMatch(/2\. Run squeue again\..*as they were before step 1/s);
});

test("a job without an end is never given a time", () => {
  expect(closing(groups.slice(0, 1))).toBe("No host has to wait.");
  expect(closing(groups.slice(0, 2))).toContain("Thu 14 Jan, 06:30");
  expect(closing(groups)).toContain("no time limit");
  const text = runbook({ added: [], rollout: { hosts: groups } } as unknown as Answer);
  expect(text).toContain("cn002: no time limit (job 8, b)");
  expect(text).toMatch(/3\. Test and load the final rules .* on ctl1\n4\. Load the rules with the bridge on cn\[001-002\]/);
});
