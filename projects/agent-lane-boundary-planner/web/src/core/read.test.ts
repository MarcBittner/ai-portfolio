import { expect, test } from "vitest";
import { parseLog, readRepo } from "./read";

const tree: Record<string, string> = {
  "package.json": '{"name":"root","workspaces":["packages/*"]}',
  "tsconfig.base.json": `{ // comment
    "compilerOptions": { "paths": { "@acme/legacy": ["libs/legacy/src/index.ts"], "@acme/legacy/*": ["libs/legacy/src/*"], } } }`,
  ".github/CODEOWNERS": "* @core\n/packages/ui/ @design\npackages/ui/src/pay/** @money # comment\n*.sql @data",
  "packages/ui/package.json": '{"name":"@acme/ui","exports":{".":"./src/index.ts","./icons":"./src/icons.tsx"}}',
  "packages/ui/src/index.ts": `export * from "./button";\nexport { Card as Panel, type CardProps } from "./card";\n// export * from "./ghost";\n`,
  "packages/ui/src/button.tsx": `export const Button = () => null;\nexport type ButtonProps = {};\nexport default Button;`,
  "packages/ui/src/card.tsx": `import { Button } from './button.js'\nexport function Card() {}\nexport interface CardProps {}\n`,
  "packages/ui/src/icons.tsx": `export const Icon = 1;`,
  "packages/ui/src/button.test.tsx": `import { Button } from "./button";`,
  "packages/ui/src/pay/form.ts": `export const f = 1`,
  "libs/legacy/project.json": '{"name":"legacy"}',
  "libs/legacy/src/index.ts": `export { old } from "./old"`,
  "libs/legacy/src/old/index.ts": `export const old = 1;`,
  "apps/web/package.json": '{"name":"web","main":"dist/main.js"}',
  "apps/web/src/main.ts": `import { Panel, Button as B } from "@acme/ui";
import {
  Icon,
} from "@acme/ui/icons";
import { Card } from "@acme/ui/src/card";
import * as all from "@acme/legacy";
import { old } from "@acme/legacy/old";
import React from "react";
const lazy = () => import("./page");
const s = "import { x } from './nowhere'";`,
  "apps/web/src/page.ts": `import "./side";`,
  "apps/web/src/side.ts": `/* import "./button" */ export {};`,
  "packages/ui/node_modules/x/index.js": `boom`,
};

const repo = readRepo(tree);
const f = (path: string) => repo.files.find((x) => x.path === path)!;
const p = (name: string) => repo.packages.find((x) => x.name === name)!;

test("packages, entries, tests and owners", () => {
  expect(repo.packages.map((x) => x.name).sort()).toEqual(["@acme/ui", "legacy", "web"]);
  expect(p("@acme/ui")).toMatchObject({ entry: "packages/ui/src/index.ts", publicFiles: ["packages/ui/src/icons.tsx"], owner: "@design", tested: true });
  expect(p("legacy")).toMatchObject({ entry: "libs/legacy/src/index.ts", owner: "@core", tested: false });
  expect(p("web").entry).toBe("apps/web/src/main.ts");
  expect(repo.owners["packages/ui/src/pay/form.ts"]).toBe("@money");
  expect(repo.files.some((x) => x.path.includes("node_modules"))).toBe(false);
});

test("imports resolve through entries, subpaths, aliases and deep paths", () => {
  expect(f("apps/web/src/main.ts").imports).toEqual([
    { to: "packages/ui/src/index.ts", names: ["Panel", "Button"] },
    { to: "packages/ui/src/icons.tsx", names: ["Icon"] },
    { to: "packages/ui/src/card.tsx", names: ["Card"] },
    { to: "libs/legacy/src/index.ts", names: null },
    { to: "libs/legacy/src/old/index.ts", names: ["old"] },
    { to: "apps/web/src/page.ts", names: null },
  ]);
  expect(f("packages/ui/src/card.tsx").imports).toEqual([{ to: "packages/ui/src/button.tsx", names: ["Button"] }]);
  expect(f("apps/web/src/side.ts").imports).toEqual([]);
});

test("an entry's names lead to the files that define them", () => {
  expect(f("packages/ui/src/index.ts").reexports).toEqual({
    Button: "packages/ui/src/button.tsx", ButtonProps: "packages/ui/src/button.tsx",
    Panel: "packages/ui/src/card.tsx", CardProps: "packages/ui/src/card.tsx",
  });
});

test("git log", () => {
  const log = "commit a1b2c3 Fix the card\n\npackages/ui/src/card.tsx\napps/web/src/main.ts\ncommit d4e5f6 Merge\ncommit 99 Move files\n\nlibs/legacy/src/old/index.ts\n";
  expect(parseLog(log)).toEqual([
    { id: "a1b2c3", title: "Fix the card", files: ["packages/ui/src/card.tsx", "apps/web/src/main.ts"] },
    { id: "99", title: "Move files", files: ["libs/legacy/src/old/index.ts"] },
  ]);
  expect(() => parseLog("hello\nworld")).toThrow(/commit/);
  expect(() => parseLog("")).toThrow(/empty/);
});

test("a folder without packages is explained", () => {
  expect(() => readRepo({ "a.ts": "x" })).toThrow(/package\.json or project\.json/);
});
