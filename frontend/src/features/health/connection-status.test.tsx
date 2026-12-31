import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { ConnectionStatus } from "./connection-status";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderWith(response: Response) {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ConnectionStatus />
    </QueryClientProvider>,
  );
}

test("muestra las dos conexiones correctas", async () => {
  renderWith(Response.json({ status: "ok", database: "ok" }));
  expect(await screen.findAllByText("Conectada")).toHaveLength(2);
});

test("distingue una base caída de una API que responde", async () => {
  renderWith(Response.json({ status: "error", database: "unavailable" }, { status: 503 }));
  expect(await screen.findByText("Sin conexión")).toBeDefined();
  expect(screen.getByText("Conectada")).toBeDefined();
});

test("avisa cuando la API no responde", async () => {
  renderWith(new Response("Internal Server Error", { status: 500 }));
  expect(await screen.findByText("Sin conexión")).toBeDefined();
  expect(screen.getByText("Sin datos")).toBeDefined();
});
