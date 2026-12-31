export type Cell = string | number | boolean | null;
export type Conversation = { id: number; title: string };
export type Turn = {
  question: string;
  sql: string | null;
  explanation: string;
  // El historial no guarda el resultado, por eso estos campos pueden faltar
  columns?: string[];
  rows?: Cell[][];
  truncated?: boolean;
};
export type Answer = Omit<Turn, "question"> & { conversation_id: number };

export class SessionExpiredError extends Error {}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init).catch(() => {
    throw new Error("No hay conexión con el servidor. Inténtalo de nuevo.");
  });
  if (response.status === 401) throw new SessionExpiredError("Tu sesión venció.");
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = (body as { detail?: unknown } | null)?.detail;
    throw new Error(typeof detail === "string" ? detail : "No se pudo completar la solicitud.");
  }
  return (await response.json()) as T;
}

export const fetchConversations = () => request<Conversation[]>("/api/conversations");

export const fetchMessages = (id: number) => request<Turn[]>(`/api/conversations/${id}/messages`);

export const askQuestion = (question: string, conversationId: number | null) =>
  request<Answer>("/api/query", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ question, conversation_id: conversationId }),
  });
