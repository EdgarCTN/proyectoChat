export type Health = {
  status: "ok" | "error";
  database: "ok" | "unavailable";
};

function isHealth(value: unknown): value is Health {
  if (typeof value !== "object" || value === null) return false;
  const { database } = value as Record<string, unknown>;
  return database === "ok" || database === "unavailable";
}

export async function fetchHealth(): Promise<Health> {
  const response = await fetch("/api/health", { signal: AbortSignal.timeout(5000) });
  // Un 503 también trae el estado, por eso se lee el cuerpo sin mirar el código
  const body: unknown = await response.json();
  if (!isHealth(body)) throw new Error("Respuesta inesperada de la API");
  return body;
}
