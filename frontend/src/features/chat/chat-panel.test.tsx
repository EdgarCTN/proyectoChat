import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { ChatPanel } from "./chat-panel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderChat(...responses: Response[]) {
  const fetchMock = vi.fn().mockImplementation(async () => Response.json([]));
  for (const response of responses) fetchMock.mockResolvedValueOnce(response);
  vi.stubGlobal("fetch", fetchMock);
  const client = new QueryClient();
  render(
    <QueryClientProvider client={client}>
      <ChatPanel />
    </QueryClientProvider>,
  );
  return client;
}

function ask() {
  fireEvent.change(screen.getByLabelText("Tu pregunta"), { target: { value: "¿Cuántos pedidos?" } });
  fireEvent.click(screen.getByRole("button", { name: "Preguntar" }));
}

test("muestra la consulta y la tabla de una respuesta", async () => {
  renderChat(
    Response.json([]),
    Response.json({
      sql: "SELECT 1",
      explanation: "Cuenta los pedidos.",
      columns: ["total"],
      rows: [[1500]],
      truncated: false,
      conversation_id: 1,
    }),
  );
  ask();
  expect(await screen.findByRole("cell", { name: "1500" })).toBeDefined();
  expect(screen.getByText("SELECT 1")).toBeDefined();
});

test("abre una conversación anterior sin filas", async () => {
  renderChat(
    Response.json([{ id: 7, title: "Ventas" }]),
    Response.json([{ question: "Ventas por mes", sql: "SELECT 2", explanation: "Suma." }]),
  );
  fireEvent.click(await screen.findByRole("button", { name: "Ventas" }));
  expect(await screen.findByText("El historial no guarda las filas del resultado.")).toBeDefined();
});

test("cierra la sesión en pantalla cuando vence", async () => {
  const client = renderChat(Response.json([]), new Response(null, { status: 401 }));
  ask();
  await waitFor(() => expect(client.getQueryData(["current-user"])).toBeNull());
});
