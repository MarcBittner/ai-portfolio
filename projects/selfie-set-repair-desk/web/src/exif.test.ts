import { expect, it } from "vitest";
import { cameraTime } from "./exif";

const bytes = (...p: (string | number[])[]) => Uint8Array.from(p.flatMap((x) => (typeof x === "string" ? [...x].map((c) => c.charCodeAt(0)) : x))).buffer;
// One IFD with a pointer to the Exif IFD, which holds one tag; written by hand, big-endian.
const jpeg = (tag: number[], text: string) => {
  const tiff = [..."MM"].map((c) => c.charCodeAt(0)).concat([0, 42, 0, 0, 0, 8, 0, 1, 0x87, 0x69, 0, 4, 0, 0, 0, 1, 0, 0, 0, 26, 0, 0, 0, 0,
    0, 1, ...tag, 0, 2, 0, 0, 0, 20, 0, 0, 0, 44, 0, 0, 0, 0]);
  return bytes([0xff, 0xd8, 0xff, 0xe1, 0, 8 + tiff.length + 20], "Exif", [0, 0], tiff, text, [0, 0xff, 0xda, 0, 0]);
};
it("reads the camera time from big-endian files", () => expect(cameraTime(jpeg([0x90, 0x03], "2021:03:09 18:04:05"))).toBe("2021-03-09T18:04:05"));
it("ignores other dates in the file", () => expect(cameraTime(jpeg([0x90, 0x04], "2021:03:09 18:04:05"))).toBeNull());
it("ignores a clock that was never set", () => expect(cameraTime(jpeg([0x90, 0x03], "0000:00:00 00:00:00"))).toBeNull());
it("ignores a day that does not exist", () => expect(cameraTime(jpeg([0x90, 0x03], "2021:02:31 18:04:05"))).toBeNull());
it("does not fall over on cut or foreign files", () => {
  const whole = jpeg([0x90, 0x03], "2021:03:09 18:04:05");
  for (let n = 0; n < whole.byteLength - 20; n++) expect(cameraTime(whole.slice(0, n))).toBeNull();
  expect(cameraTime(bytes("GIF89a not a jpeg"))).toBeNull();
});
