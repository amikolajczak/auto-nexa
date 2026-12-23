import { defineConfig, devices } from "@playwright/test";

// End-to-end tests against the production images (docker-compose.e2e.yml). Start that stack
// first; E2E_WEB_URL / E2E_API_URL point elsewhere when needed.
export default defineConfig({
  testDir: "./e2e",
  // One worker: the tests share one database, and each run of the stack starts from the seed.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_WEB_URL ?? "http://localhost:18080",
    locale: "en-GB",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
