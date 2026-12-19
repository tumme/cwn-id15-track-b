import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  serverExternalPackages: ["pg"],
  outputFileTracingIncludes: { "/*": ["./db/schema.sql"] },
};

export default nextConfig;
