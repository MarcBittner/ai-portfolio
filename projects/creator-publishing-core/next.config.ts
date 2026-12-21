import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  transpilePackages: ["react-native-web"],
  serverExternalPackages: ["sql.js"],
  outputFileTracingIncludes: {
    "/api/graphql": ["./node_modules/sql.js/dist/sql-wasm.wasm"],
    "/health": ["./node_modules/sql.js/dist/sql-wasm.wasm"],
  },
  webpack(config) {
    config.resolve.alias = {
      ...(config.resolve.alias ?? {}),
      "react-native$": "react-native-web",
    };
    config.resolve.extensions = [
      ".web.tsx",
      ".web.ts",
      ...(config.resolve.extensions ?? []),
    ];
    return config;
  },
};

export default nextConfig;
