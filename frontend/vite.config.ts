import { readFileSync } from "node:fs"
import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vitest/config"

// In development the API runs on :8000 and is proxied under /api, exactly like the
// Vercel rewrite in production, so the refresh cookie is always first-party.
// Where scripts/copy-ocr-assets.mjs puts the in-browser OCR engine (versioned for caching).
const ocrVersion = JSON.parse(readFileSync(path.resolve(__dirname, "node_modules/tesseract.js/package.json"), "utf8")).version

export default defineConfig({
  plugins: [react(), tailwindcss()],
  define: { __OCR_BASE__: JSON.stringify(`/ocr/${ocrVersion}`) },
  resolve: {
    alias: { "@": path.resolve(__dirname, "./src") },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: process.env.VITE_API_PROXY ?? "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks: { react: ["react", "react-dom", "react-router-dom"], query: ["@tanstack/react-query"] },
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: false,
    include: ["src/**/*.test.{ts,tsx}"],
  },
})
