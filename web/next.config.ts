import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Sitio de marketing 100% estático: `npm run build` genera web/out.
  output: "export",
  images: { unoptimized: true },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
