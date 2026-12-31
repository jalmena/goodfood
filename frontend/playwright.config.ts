import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";
import { RECEIVER } from "./e2e/helpers";

// End to end on a phone-sized Chromium, against the real server serving the built interface.
// `pnpm build` first. The server gets a data directory of its own for every run, so a run starts from a
// goodfood nobody has claimed and leaves nothing behind in anybody's kitchen. Its notices go to a receiver
// that the run starts beside it, so nothing leaves the machine.
const port = 8795;
const dataDir = process.env.GOODFOOD_E2E_DATA ?? join(tmpdir(), `goodfood-e2e-${Date.now()}`);

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  // One server and one kitchen for the whole run: the tests are a single journey, told in order.
  fullyParallel: false,
  workers: 1,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: "retain-on-failure",
    locale: "es-ES",
    timezoneId: "Europe/Madrid",
  },
  projects: [{ name: "phone", use: { ...devices["Pixel 7"] } }],
  webServer: [
    {
      command: "node e2e/receiver.ts",
      url: RECEIVER,
      reuseExistingServer: false,
      env: { RECEIVER_PORT: new URL(RECEIVER).port },
    },
    {
      command: "uv run goodfood serve",
      cwd: "../backend",
      url: `http://127.0.0.1:${port}/healthz`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        GOODFOOD_DATA_DIR: dataDir,
        GOODFOOD_HOST: "127.0.0.1",
        GOODFOOD_PORT: String(port),
        GOODFOOD_STATIC_DIR: join(process.cwd(), "dist"),
        GOODFOOD_TIMEZONE: "Europe/Madrid",
        // A run that lasts past the server's first look at its backups gets one written: keep it a light one.
        GOODFOOD_BACKUP_WORK_FACTOR: "10",
        // Notices go to the run's own receiver, and a tap on one would lead back to this server.
        GOODFOOD_NOTIFY_URL: `${RECEIVER}/api/webhook/goodfood-e2e`,
        GOODFOOD_PUBLIC_URL: `http://127.0.0.1:${port}`,
      },
    },
  ],
});
