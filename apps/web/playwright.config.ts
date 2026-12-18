// Browser tests (P3-05). They run against the dev stack: hub in Docker on :8000, a worker (real or mock), Vite on :5173.
// Logins come from deploy/.env (git-ignored) or the environment; nothing secret is written here.
import { defineConfig } from "@playwright/test";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const envFile = fileURLToPath(new URL("../../deploy/.env", import.meta.url));
if (existsSync(envFile)) {
  for (const line of readFileSync(envFile, "utf-8").split(/\r?\n/)) {
    const m = line.match(/^(TIP_DEV_[A-Z_]+|TIP_OTP_FIXED_CODE)=(.*)$/);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2];
  }
}

export default defineConfig({
  testDir: "e2e",
  timeout: 15 * 60_000,              // the first parse on a cold GPU worker can take minutes (B-01)
  expect: { timeout: 15_000 },
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:5173", trace: "retain-on-failure" },
  webServer: { command: "npm run dev", url: "http://localhost:5173", reuseExistingServer: true, timeout: 120_000 },
});
