import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { parseStoryboard, toVtt } from "../src/storyboard.js";
import { checkAccessibility, contrast } from "../src/check.js";
import { buildPackage } from "../src/package.js";
import { zip } from "../src/zip.js";
import { server } from "../src/server.js";
import { createLms } from "../public/lms.js";

const sample = readFileSync(new URL("../public/sample.txt", import.meta.url), "utf8");
const failed = (source) => checkAccessibility(parseStoryboard(source).module).filter((c) => !c.passed).map((c) => c.id);

test("sample storyboard parses and passes every check", () => {
  const { module, problems } = parseStoryboard(sample);
  assert.deepEqual(problems, []);
  assert.equal(module.slides.length, 3);
  assert.deepEqual(module.questions.map((q) => q.answer), [1, 2]);
  assert.deepEqual(failed(sample), []);
});

test("missing alt text, low contrast and missing narration are reported", () => {
  assert.deepEqual(failed(sample.replace(/^(image: field).*$/m, "$1")), ["alt"]);
  assert.deepEqual(failed(sample.replace(/^accent:.*$/m, "accent: #9fd3b4")), ["contrast"]);
  assert.deepEqual(failed(sample.replace(/^narration:.*$/m, "")), ["captions"]);
  assert.equal(contrast("#000000", "#ffffff"), 21);
});

test("storyboard mistakes name the line or the block", () => {
  const { problems } = parseStoryboard("# T\n## Question: q\n- a\n- b\ncolour: red");
  assert.ok(problems.includes('line 5: "colour" is not used here'));
  assert.ok(problems.includes("add at least one slide"));
  assert.ok(problems.some((p) => p.startsWith("question 1")));
});

test("captions have increasing WebVTT times", () => {
  assert.match(toVtt("One two three four five. Six."), /^WEBVTT\n\n1\n00:00:00\.000 --> 00:00:02\.000\n.*\n\n2\n00:00:02\.000 --> 00:00:03\.500\nSix\./);
});

test("package lists every file in the manifest and unzips intact", () => {
  for (const standard of ["1.2", "2004"]) {
    const files = buildPackage(parseStoryboard(sample.replace("standard: 1.2", `standard: ${standard}`)).module);
    for (const name of Object.keys(files).filter((n) => n !== "imsmanifest.xml")) {
      assert.ok(files["imsmanifest.xml"].includes(`<file href="${name}"/>`), name);
    }
    const dir = mkdtempSync(join(tmpdir(), "scorm-"));
    writeFileSync(join(dir, "m.zip"), zip(files));
    const python = "import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); assert z.testzip() is None; print(z.read('imsmanifest.xml').decode(), end='')";
    assert.equal(execFileSync("python3", ["-I", "-c", python, join(dir, "m.zip")], { encoding: "utf8" }), files["imsmanifest.xml"]);
  }
});

test("storyboard text cannot break out of the course page", () => {
  const files = buildPackage(parseStoryboard(sample.replace("Why the plan matters", "</script><img src=x>")).module);
  assert.ok(!files["index.html"].includes("</script><img"));
});

test("test LMS refuses calls before start and bad values", () => {
  const { api } = createLms(false);
  assert.equal(api.LMSSetValue("cmi.core.lesson_status", "passed"), "false");
  api.LMSInitialize("");
  assert.equal(api.LMSSetValue("cmi.core.lesson_status", "done"), "false");
  assert.equal(api.LMSGetLastError(), "405");
  assert.equal(api.LMSSetValue("cmi.core.score.raw", "100"), "true");
});

test("server blocks packaging until the checks pass", async (t) => {
  const app = server().listen(0);
  t.after(() => app.close());
  await new Promise((resolve) => app.once("listening", resolve));
  const url = `http://127.0.0.1:${app.address().port}`;
  assert.equal((await fetch(`${url}/health`)).status, 200);
  assert.equal((await fetch(`${url}/api/package`, { method: "POST", body: sample })).headers.get("content-type").split(";")[0], "application/zip");
  assert.equal((await fetch(`${url}/api/package`, { method: "POST", body: sample.replace(/^accent:.*$/m, "accent: #eeeeee") })).status, 422);
  assert.equal((await fetch(`${url}/api/build`, { method: "POST", body: "x".repeat(70000) })).status, 413);
});
