import type { NextConfig } from "next";

export default {
  output: "standalone",
  outputFileTracingRoot: import.meta.dirname,
  outputFileTracingIncludes: { "/**": ["./db/schema.sql"] },
  poweredByHeader: false,
} satisfies NextConfig;
