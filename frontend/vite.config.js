import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      "/speech": { target: "http://127.0.0.1:5001", rewrite: (p) => p.replace(/^\/speech/, "") },
      "/api": "http://127.0.0.1:8080",
    },
  },
  test: { environment: "jsdom", globals: true },
});
