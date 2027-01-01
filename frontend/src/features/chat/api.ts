import { request } from "@/lib/request";

export { SessionExpiredError } from "@/lib/request";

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

export const fetchConversations = (connectionId: number | null) =>
  request<Conversation[]>(
    connectionId === null ? "/api/conversations" : `/api/conversations?connection_id=${connectionId}`,
  );

export const fetchMessages = (id: number) => request<Turn[]>(`/api/conversations/${id}/messages`);

export const askQuestion = (
  question: string,
  conversationId: number | null,
  connectionId: number | null,
) =>
  request<Answer>("/api/query", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      question,
      conversation_id: conversationId,
      connection_id: connectionId,
    }),
  });
