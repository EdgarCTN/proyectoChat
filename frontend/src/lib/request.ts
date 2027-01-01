export class SessionExpiredError extends Error {}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init).catch(() => {
    throw new Error("No hay conexión con el servidor. Inténtalo de nuevo.");
  });
  if (response.status === 401) throw new SessionExpiredError("Tu sesión venció.");
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new Error(typeof detail === "string" ? detail : "No se pudo completar la solicitud.");
  }
  // Al borrar no hay cuerpo que leer
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
