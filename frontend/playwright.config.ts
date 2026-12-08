import { defineConfig, devices } from "@playwright/test";

const runningUrl = process.env.PLAYWRIGHT_BASE_URL;
const baseURL = runningUrl || "http://127.0.0.1:3000";
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;

export default defineConfig({
  testDir: "./tests",
  timeout: 45_000,
  expect: { timeout: 12_000 },
  workers: 1,
  retries: 0,
  use: {
    baseURL,
    ...devices["Desktop Chrome"],
    launchOptions: { executablePath },
    trace: "retain-on-failure",
  },
  webServer: runningUrl ? undefined : {
    command: "npm run dev -- --hostname 127.0.0.1",
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 90_000,
  },
});
