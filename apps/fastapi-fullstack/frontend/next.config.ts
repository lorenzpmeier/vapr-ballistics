import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  // Always emit a standalone bundle for Docker deployment.
  output: "standalone",

  // In the Docker builder stage node_modules are hoisted to /app (the
  // monorepo root), so Next.js detects /app as the workspace root and mirrors
  // the project path inside the standalone output directory:
  //   .next/standalone/apps/fastapi-fullstack/frontend/server.js
  //
  // outputFileTracingRoot makes this explicit and ensures dependency tracing
  // walks up to the monorepo root where the hoisted node_modules actually live.
  outputFileTracingRoot: path.join(__dirname, "../../../"),

  experimental: {
    optimizePackageImports: ["lucide-react"],
  },
  typescript: {
    ignoreBuildErrors: false,
  },
};

export default nextConfig;
