import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server proxies API and MCP traffic to a locally running
// `basic-memory serve` instance so the SPA works against real data.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/v2": "http://127.0.0.1:8000",
      "/proxy": "http://127.0.0.1:8000",
      "/mcp": "http://127.0.0.1:8000",
    },
  },
  build: {
    outDir: "dist",
  },
});
