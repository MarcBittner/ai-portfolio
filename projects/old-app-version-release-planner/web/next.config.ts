import type { NextConfig } from "next";

const config: NextConfig = {
  output: "export",
  // Only `next dev` answers rewrites; in the container one server gives both the page and the API.
  ...(process.env.NODE_ENV === "development" && {
    output: undefined,
    rewrites: async () => [{ source: "/api/:path*", destination: "http://127.0.0.1:8080/api/:path*" }],
  }),
};
export default config;
