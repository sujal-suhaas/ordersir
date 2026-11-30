import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: process.env.ORDERSIR_TEST_URL || "http://localhost:3000",
    channel: process.env.ORDERSIR_BROWSER_CHANNEL || undefined,
  },
});
