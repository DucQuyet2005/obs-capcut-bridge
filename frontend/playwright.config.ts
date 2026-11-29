import { defineConfig } from "@playwright/test";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
const frontendDir = dirname(fileURLToPath(import.meta.url));
const backendDir = resolve(frontendDir, "../backend");
const python = resolve(backendDir, ".venv/Scripts/python.exe");
export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: "http://127.0.0.1:5173" },
  webServer: [
    {
      command: '"' + python + '" -m uvicorn app.main:app --host 127.0.0.1 --port 8765',
      cwd: backendDir,
      url: "http://127.0.0.1:8765/api/v1/health",
      reuseExistingServer: !process.env.CI,
    },
    {
      command: "bun run dev",
      cwd: frontendDir,
      url: "http://127.0.0.1:5173",
      reuseExistingServer: !process.env.CI,
    },
  ],
});