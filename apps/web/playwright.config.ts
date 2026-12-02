import { defineConfig } from "@playwright/test";

// Runs against the live local stack: core containers, API on 8001 (APP_ENV=dev) and `pnpm dev`.
export default defineConfig({
  testDir: "e2e",
  // Live Gemini free tier: run one test at a time and allow one retry for a rate-limited answer.
  workers: 1,
  retries: 1,
  timeout: 90_000,
  expect: { timeout: 30_000 },
  reporter: [["list"]],
  use: { baseURL: "http://localhost:5173", channel: "chrome", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 900 } } },
    { name: "tablet", use: { viewport: { width: 834, height: 1112 } } },
  ],
});
