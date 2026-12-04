import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Studio frontend. `npm run dev:web` proxies the API to `kb serve` on :8000;
// `npm run build:web` writes web-dist/, which `kb serve` hosts directly.
export default defineConfig({
  root: "web",
  plugins: [react()],
  resolve: { dedupe: ["react", "react-dom", "remotion"] },
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
  build: { outDir: "../web-dist", emptyOutDir: true },
});
