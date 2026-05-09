import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8799",
        changeOrigin: true,
        // Lightcone browser runs block the POST until the loop completes (minutes).
        timeout: 0,
        proxyTimeout: 0,
      },
    },
  },
});
