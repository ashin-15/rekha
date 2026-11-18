import type { NextConfig } from "next";
import { resolve } from "node:path";

const config: NextConfig = {
  // Mock responses are the shared contract examples in this repository.
  turbopack: { root: resolve(process.cwd(), "../..") },
};

export default config;
