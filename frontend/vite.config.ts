import { resolve } from "path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server runs on 5173 and proxies API calls to the backend so the
// frontend can call relative paths (e.g. /health, /chat) without CORS issues.
export default defineConfig({
  plugins: [react()],
  build: {
    // Two build targets: the main app and the embeddable widget page.
    rollupOptions: {
      input: {
        main: resolve(__dirname, "index.html"),
        widget: resolve(__dirname, "widget.html"),
      },
    },
  },
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/health": { target: "http://localhost:8000", changeOrigin: true },
      "/api": { target: "http://localhost:8000", changeOrigin: true },
      "/chat": { target: "http://localhost:8000", changeOrigin: true },
      "/ingest": { target: "http://localhost:8000", changeOrigin: true },
      "/sources": { target: "http://localhost:8000", changeOrigin: true },
      "/analytics": { target: "http://localhost:8000", changeOrigin: true },
      "/auth": { target: "http://localhost:8000", changeOrigin: true },
      "/users": { target: "http://localhost:8000", changeOrigin: true },
      "/suggestions": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
