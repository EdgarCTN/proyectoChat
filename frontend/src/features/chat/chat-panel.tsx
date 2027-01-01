"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";

import {
  askQuestion,
  fetchConversations,
  fetchMessages,
  SessionExpiredError,
  type Turn,
} from "./api";
import { TurnView } from "./turn-view";

// connectionId vacío es la demo de ventas
export function ChatPanel({ connectionId = null }: { connectionId?: number | null }) {
  const client = useQueryClient();
  const input = useRef<HTMLTextAreaElement>(null);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");

  const conversations = useQuery({
    queryKey: ["chat", "conversations", connectionId],
    queryFn: () => fetchConversations(connectionId),
    retry: false,
  });
  const open = useMutation({
    mutationFn: fetchMessages,
    onSuccess: (messages, id) => {
      setConversationId(id);
      setTurns(messages);
    },
  });
  const ask = useMutation({
    mutationFn: (text: string) => askQuestion(text, conversationId, connectionId),
    onSuccess: (answer, text) => {
      setConversationId(answer.conversation_id);
      setTurns((previous) => [...previous, { ...answer, question: text }]);
      setQuestion("");
      void client.invalidateQueries({ queryKey: ["chat", "conversations"] });
    },
  });

  const expired = [conversations.error, open.error, ask.error].some(
    (error) => error instanceof SessionExpiredError,
  );
  useEffect(() => {
    // Sin usuario, el panel de acceso vuelve a pedir el ingreso
    if (expired) client.setQueryData(["current-user"], null);
  }, [expired, client]);

  // Cambiar de conversación a mitad de una respuesta la mostraría donde no corresponde
  const busy = ask.isPending || open.isPending;

  function submit(event: FormEvent) {
    event.preventDefault();
    open.reset();
    ask.mutate(question.trim());
    // El botón se desactiva al enviar y el foco del teclado se perdería
    input.current?.focus();
  }

  function show(id: number | null) {
    if (busy || (id !== null && id === conversationId)) return;
    ask.reset();
    open.reset();
    if (id !== null) return open.mutate(id);
    setConversationId(null);
    setTurns([]);
  }

  return (
    <div className="mt-8 space-y-6">
      <nav aria-label="Conversaciones">
        <h2 className="sr-only">Conversaciones</h2>
        <Button variant="outline" size="sm" className="aria-disabled:opacity-50" aria-disabled={busy} onClick={() => show(null)}>
          Nueva conversación
        </Button>
        {conversations.isPending && <p className="mt-3 text-muted">Cargando conversaciones</p>}
        {conversations.isError && (
          <p role="alert" className="mt-3 text-danger">
            No se pudieron cargar tus conversaciones. {conversations.error.message}
          </p>
        )}
        {conversations.data?.length === 0 && (
          <p className="mt-3 text-muted">Todavía no tienes conversaciones.</p>
        )}
        <ul className="mt-3 max-h-40 overflow-y-auto">
          {conversations.data?.map(({ id, title }) => (
            <li key={id}>
              <button
                type="button"
                className="w-full truncate py-1 text-left text-sm hover:underline aria-[current]:font-semibold"
                aria-current={id === conversationId ? "true" : undefined}
                aria-disabled={busy}
                title={title}
                onClick={() => show(id)}
              >
                {title}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <section aria-label="Chat" className="space-y-4">
        <h2 className="sr-only">Chat</h2>
        {open.isPending && <p className="text-muted">Abriendo la conversación</p>}
        {open.isError && (
          <p role="alert" className="text-danger">
            {open.error.message}
          </p>
        )}
        {turns.length === 0 && !busy && (
          <p className="text-muted">
            {connectionId === null
              ? "Pregunta sobre las ventas. Por ejemplo: ¿cuáles son los 5 productos más vendidos?"
              : "Pregunta sobre las tablas de esta base."}
          </p>
        )}
        {turns.map((turn, index) => (
          <TurnView key={index} turn={turn} />
        ))}
        <p role="status" className={ask.isSuccess ? "sr-only" : "text-muted"}>
          {ask.isPending && "Generando y ejecutando la consulta"}
          {ask.isSuccess && "Respuesta lista"}
        </p>
        {ask.isError && (
          <p role="alert" className="text-danger">
            {ask.error.message}
          </p>
        )}
        <form onSubmit={submit}>
          <label className="block text-sm font-medium">
            Tu pregunta
            <textarea
              ref={input}
              className="mt-1 w-full rounded-md border border-border bg-transparent p-3 text-sm focus-visible:outline-2 focus-visible:outline-primary"
              rows={3}
              maxLength={500}
              readOnly={busy}
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
            />
          </label>
          <p className="mt-1 text-sm text-muted">
            No escribas datos personales. Cada pregunta se responde por separado.
          </p>
          <Button type="submit" className="mt-3" disabled={busy || question.trim().length < 3}>
            Preguntar
          </Button>
        </form>
      </section>
    </div>
  );
}
