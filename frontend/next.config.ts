import type { NextConfig } from "next";

const apiUrl = process.env.API_URL ?? "http://localhost:8000";

const config: NextConfig = {
  // Evita que next dev cree AGENTS.md dentro del repositorio
  agentRules: false,
  experimental: { agentUpgrade: false },
  // El navegador habla solo con Next, así no hace falta abrir CORS en la API
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
  // En Windows los cambios de archivos no siempre avisan al contenedor
  watchOptions: process.env.WATCH_POLLING ? { pollIntervalMs: 1000 } : undefined,
};

export default config;
