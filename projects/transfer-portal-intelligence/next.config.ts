import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  images: { unoptimized: true },
  poweredByHeader: false,
  serverExternalPackages: ["@electric-sql/pglite"],
};

export default config;
