import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@contracts": fileURLToPath(new URL("../../contracts", import.meta.url)) } },
  server: {
    port: 5173,
    fs: { allow: ["../.."] },
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  test: { environment: "jsdom", include: ["src/**/*.test.{ts,tsx}"] },   // e2e/ is Playwright, not Vitest
});
