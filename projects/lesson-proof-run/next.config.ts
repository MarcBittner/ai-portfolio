import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  outputFileTracingRoot: import.meta.dirname,
  // The step and data files are read at run time from the project folder, which the image copies as a whole.
  outputFileTracingExcludes: { "/*": ["./data/**", "./lessons/**", "./reserve/**", "./eval/**", "./tests/**", "./docs/**"] },
  serverExternalPackages: ["pg"],
  poweredByHeader: false,
  turbopack: { root: import.meta.dirname, rules: { "*.css": { loaders: ["@tailwindcss/turbopack"] } } },
  async headers() {
    return [{ source: "/(.*)", headers: [{ key: "X-Content-Type-Options", value: "nosniff" }, { key: "Referrer-Policy", value: "same-origin" }] }];
  },
};

export default config;
