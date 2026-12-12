import { build } from "esbuild";

await build({
  entryPoints: ["web/app.tsx"],
  bundle: true,
  minify: true,
  outfile: "public/app.js",
  define: { "process.env.NODE_ENV": '"production"' },
});
