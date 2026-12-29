import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

// The aubergine of brand/tokens.css, as the manifest needs it: a plain sRGB value.
const AUBERGINE = "#3c1635";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["favicon.svg", "brand/*.svg", "fonts/*.woff2", "icons/*.png"],
      manifest: {
        name: "goodfood",
        short_name: "goodfood",
        description: "La carta de tu casa.",
        lang: "es",
        start_url: "/",
        scope: "/",
        display: "standalone",
        background_color: AUBERGINE,
        theme_color: AUBERGINE,
        icons: [
          { src: "icons/icono-192.png", sizes: "192x192", type: "image/png" },
          { src: "icons/icono-512.png", sizes: "512x512", type: "image/png" },
          { src: "icons/icono-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
      },
      workbox: { navigateFallbackDenylist: [/^\/api\//, /^\/healthz$/] },
    }),
  ],
  // The design tokens live in brand/, one level above this project.
  server: { port: 5173, fs: { allow: [".."] }, proxy: { "/api": "http://127.0.0.1:8080", "/healthz": "http://127.0.0.1:8080" } },
  build: { target: "es2022", sourcemap: false },
});
