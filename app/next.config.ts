import type { NextConfig } from "next";

// Export statique : le Worker Cloudflare sert ces fichiers, et les apps Capacitor (étape 4)
// embarqueront les mêmes fichiers. Toute la logique et toute la sécurité sont dans l'API.
const config: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  poweredByHeader: false,
  // En développement, l'API tourne avec `wrangler dev` sur le port 8787.
  ...(process.env.NODE_ENV === "development"
    ? { rewrites: async () => [{ source: "/api/:path*", destination: "http://localhost:8787/api/:path*" }] }
    : {}),
};

export default config;
