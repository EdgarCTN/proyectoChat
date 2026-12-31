import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { AuthPanel } from "./auth-panel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function submitWith(response: Response) {
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
    .mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AuthPanel />
    </QueryClientProvider>,
  );
  fireEvent.change(await screen.findByLabelText("Usuario"), { target: { value: "ana" } });
  fireEvent.change(screen.getByLabelText("Contraseña"), { target: { value: "clave-segura" } });
  fireEvent.click(screen.getByRole("button", { name: "Ingresar" }));
}

test("muestra la sesión después de ingresar", async () => {
  await submitWith(Response.json({ username: "ana" }));
  expect(await screen.findByRole("button", { name: "Cerrar sesión" })).toBeDefined();
});

test("muestra el motivo cuando las credenciales fallan", async () => {
  await submitWith(
    Response.json({ detail: "Usuario o contraseña incorrectos." }, { status: 401 }),
  );
  expect((await screen.findByRole("alert")).textContent).toBe("Usuario o contraseña incorrectos.");
});
