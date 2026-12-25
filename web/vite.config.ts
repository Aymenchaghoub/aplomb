import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const api = process.env.APLOMB_API ?? "http://127.0.0.1:8400";

export default defineConfig({
  plugins: [react()],
  // The API checks the Host and Origin headers: in development the proxy speaks as the API itself.
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: { "/api": { target: api, changeOrigin: true, headers: { origin: api } } },
  },
  build: { target: "es2023", chunkSizeWarningLimit: 900 },
});
