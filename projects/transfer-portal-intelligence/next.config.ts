import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  images: { unoptimized: true },
  poweredByHeader: false,
  redirects: async () => [["/lists", "/coach/lists"], ["/teams", "/coach/teams"], ["/feed", "/coach/feed"], ["/review", "/coach/review"], ["/insights", "/coach/trends"], ["/pipeline", "/data"], ["/athletes/:id", "/players/:id"]]
    .map(([source, destination]) => ({ source, destination, permanent: false })),
  headers: async () => [{ source: "/:path*", headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }] }],
  allowedDevOrigins: ["upr-dev"],
};

export default config;
