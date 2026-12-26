import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

// In production the site is exported as static files and served by FastAPI.
// In development, `next dev` forwards API calls to the FastAPI server.
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8010";

export default function config(phase: string): NextConfig {
  if (phase === PHASE_DEVELOPMENT_SERVER) {
    return {
      async rewrites() {
        return [
          { source: "/api/:path*", destination: `${API_URL}/api/:path*` },
          { source: "/docs", destination: `${API_URL}/docs` },
          { source: "/openapi.json", destination: `${API_URL}/openapi.json` },
        ];
      },
    };
  }
  return { output: "export", images: { unoptimized: true } };
}
