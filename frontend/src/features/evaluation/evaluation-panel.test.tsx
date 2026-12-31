import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { EvaluationPanel } from "./evaluation-panel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("muestra aciertos y errores al abrir el panel", async () => {
  const report = {
    model: "modelo",
    total: 2,
    correct: 1,
    average_seconds: 3,
    max_seconds: 4,
    cases: [
      { id: "a", question: "Uno", status: "correct", seconds: 2, sql: "SELECT 1" },
      { id: "b", question: "Dos", status: "wrong", seconds: 4, sql: null },
    ],
  };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json([report])));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <EvaluationPanel />
    </QueryClientProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Ver evaluación" }));
  expect(await screen.findByText(/1 aciertos y 1 errores/)).toBeDefined();
  expect(screen.getByText("Resultado distinto")).toBeDefined();
});
