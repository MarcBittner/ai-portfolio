import { readFileSync } from "fs";
import { join } from "path";
import postcss from "postcss";
import tailwind from "tailwindcss";
import config from "../tailwind.config";

const ROOT = join(__dirname, "..");

it("keeps the colours of all three status labels in the built stylesheet", async () => {
  const content = ["app", "components"].map((d) => join(ROOT, d, "**/*.{ts,tsx}"));
  const css = (await postcss([tailwind({ ...config, content })]).process(readFileSync(join(ROOT, "app/globals.css"), "utf8"), { from: undefined })).css;
  for (const s of ["portal", "committed", "rostered"]) expect(css).toMatch(new RegExp(`\\.b-${s}[^{]*\\{[^}]*background-color`));
});
