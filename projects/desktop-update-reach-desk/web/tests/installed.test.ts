import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { formatInstalled, parseInstalled } from "../src/core/installed.ts";
import { SAMPLE_INSTALLED } from "../src/core/samples.ts";
import { installed } from "./helpers.ts";

it("reads back what it writes", () => {
  expect(parseInstalled(formatInstalled(installed)).groups).toEqual(installed);
});

it("keeps the good rows and names each bad one by line", () => {
  const { groups, problems } = parseInstalled(
    'platform,arch,version,os,trusts,users,weekly_open_pct\nwindows,x64,1.2.3,10.0.19045,"Acme, Inc.",5,50\nlinux,x64,1,,x,-4,400\nmac,arm64,1.2.3,,TEAM,3,20\n');
  expect(groups).toHaveLength(1);
  expect(groups[0]!.trusts).toEqual(["Acme, Inc."]);
  expect(problems[0]).toMatch(/line 3.*platform.*version.*users.*weekly_open_pct/i);
  expect(problems[1]).toMatch(/line 4.*os/i);
});

it("ships the sample list as a file for the command line", () => {
  expect(readFileSync(new URL("../installed.sample.csv", import.meta.url), "utf8")).toBe(SAMPLE_INSTALLED);
});
