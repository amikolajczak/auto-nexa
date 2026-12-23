/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
  },
  // Unit tests only; e2e/ holds the Playwright suite (npm run e2e).
  test: {
    include: ["src/**/*.test.ts"],
  },
});
