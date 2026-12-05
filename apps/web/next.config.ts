import type { NextConfig } from "next";
import { resolve } from "node:path";

const config: NextConfig = {
  // Verification builds must not replace a running development server's files.
  distDir: process.env.AIGNITE_NEXT_DIST_DIR || ".next",
  // Mock responses are the shared contract examples in this repository.
  turbopack: { root: resolve(process.cwd(), "../..") },
};

export default config;
