import { defineConfig } from "@playwright/test";
import path from "node:path";
const url = "http://127.0.0.1:8019";
process.env.SS_TEST_DB ??= path.resolve("../.cache/temp/browser-" + Date.now());
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 90000,
  use: {
    baseURL: url,
    channel: "chrome",
    screenshot: "off",
    trace: "off",
    video: "off",
  },
  webServer: {
    command:
      ".venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8019 --log-level warning",
    cwd: "../backend",
    url: url + "/api/v1/system/health",
    env: { SS_HOME: process.env.SS_TEST_DB },
    reuseExistingServer: false,
  },
});
