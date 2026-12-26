import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { compare } from "../engine";
import { wiresharkFilter } from "./Evidence";
import { progress } from "./progress";
import { parseRoute, routeHash } from "./route";

const load = (name: string) => {
  const file = (side: string) => readFileSync(new URL(`../../public/samples/${name}-${side}.pcap`, import.meta.url));
  return compare(file("camera"), file("post")).report;
};

test("an address keeps the place, and a broken one leads to the first sample", () => {
  const place = { id: "tunnel", round: 2, step: "sheet" as const };
  expect(parseRoute(routeHash(place))).toEqual(place);
  for (const bad of ["", "#x/9", "#tunnel/7", "#tunnel/-1/<b>", "#tunnel/1.5"]) expect(parseRoute(bad)).toEqual({ id: "tunnel", round: 1, step: "" });
});

test("the next capture says whether the change worked", () => {
  const [one, two, three] = ["tunnel-1", "tunnel-2", "tunnel-3"].map(load);
  expect(progress(one, two)).toContain("The packet size change worked");
  expect(progress(one, two)).toContain("next fault");
  expect(progress(two, three)).toContain("The bitrate change worked");
  expect(progress(one, one)).toContain("did not take: 1,563");
  expect(progress(two, two)).toContain("still full");
});

test("the Wireshark filters select the lost packets", () => {
  expect(wiresharkFilter(load("tunnel-1"))).toBe("ip.len > 1340");
  expect(wiresharkFilter(load("fade-1"))).toMatch(/^rtp\.seq in \{\d+(, \d+){11}\}$/);
  expect(wiresharkFilter(load("tunnel-3"))).toBe("");
});
