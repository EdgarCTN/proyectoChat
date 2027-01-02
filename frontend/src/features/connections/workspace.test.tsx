import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Workspace } from "./workspace";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const saved = {
  id: 3,
  name: "prueba",
  engine: "postgresql" as "postgresql" | "mysql" | "sqlite",
  host: "db",
  port: 5432,
  database: "prueba",
  username: "lector",
};

function renderWorkspace(connections = [saved]) {
  let list = connections;
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "DELETE") return new Response(null, { status: 204 });
    if (url === "/api/connections/sqlite") {
      const file = { ...saved, id: 4, name: "libros", engine: "sqlite" as const };
      list = [...list, file];
      return Response.json(file, { status: 201 });
    }
    if (url === "/api/connections/test") return Response.json({ tables: ["libros"] });
    if (url === "/api/connections") {
      if (init?.method !== "POST") return Response.json(list);
      list = [...list, saved];
      return Response.json(saved, { status: 201 });
    }
    if (url === "/api/query") {
      return Response.json({ sql: null, explanation: "Lista.", conversation_id: 1 });
    }
    return Response.json([]);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Workspace />
    </QueryClientProvider>,
  );
  return fetchMock;
}

async function choose() {
  await screen.findByRole("option", { name: "prueba" });
  fireEvent.change(screen.getByLabelText("Base de datos", { selector: "select" }), {
    target: { value: "3" },
  });
}

function fill() {
  fireEvent.click(screen.getByRole("button", { name: "Agregar conexión" }));
  const values = {
    Nombre: "prueba",
    Servidor: "db",
    "Usuario de lectura": "lector",
    "Clave del usuario": "clave",
  };
  for (const [label, value] of Object.entries(values)) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
  fireEvent.change(screen.getByRole("textbox", { name: "Base de datos" }), {
    target: { value: "prueba" },
  });
}

test("pregunta sobre la base elegida y pide su historial", async () => {
  const fetchMock = renderWorkspace();
  await choose();
  fireEvent.change(screen.getByLabelText("Tu pregunta"), { target: { value: "qué libros hay" } });
  fireEvent.click(screen.getByRole("button", { name: "Preguntar" }));
  expect(await screen.findByText("Lista.")).toBeDefined();
  const call = fetchMock.mock.calls.find(([url]) => url === "/api/query");
  expect(JSON.parse(String(call?.[1]?.body)).connection_id).toBe(3);
  expect(fetchMock.mock.calls.map(([url]) => url)).toContain("/api/conversations?connection_id=3");
});

test("prueba la conexión sin guardarla", async () => {
  const fetchMock = renderWorkspace([]);
  fill();
  fireEvent.click(screen.getByRole("button", { name: "Probar conexión" }));
  expect(await screen.findByText("Conexión correcta. Tablas: libros")).toBeDefined();
  const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts.map(([url]) => url)).toEqual(["/api/connections/test"]);
});

test("guarda la conexión y la deja elegida", async () => {
  renderWorkspace([]);
  fill();
  fireEvent.click(screen.getByRole("button", { name: "Guardar conexión" }));
  expect(await screen.findByText("lector en db:5432, base prueba")).toBeDefined();
});

test("borra solo después de confirmar", async () => {
  const fetchMock = renderWorkspace();
  await choose();
  const deleted = () => fetchMock.mock.calls.some(([, init]) => init?.method === "DELETE");
  fireEvent.click(screen.getByRole("button", { name: "Borrar conexión" }));
  expect(deleted()).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));
  await waitFor(() => expect(screen.queryByRole("option", { name: "prueba" })).toBeNull());
  expect(deleted()).toBe(true);
});

test("sube un archivo SQLite y lo deja elegido", async () => {
  const fetchMock = renderWorkspace([]);
  fireEvent.click(screen.getByRole("button", { name: "Agregar conexión" }));
  fireEvent.click(screen.getByRole("radio", { name: "Archivo SQLite" }));
  fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "libros" } });
  fireEvent.change(screen.getByLabelText(/Archivo SQLite, máximo/), {
    target: { files: [new File(["x"], "libros.db")] },
  });
  fireEvent.submit(screen.getByRole("form", { name: "Subir SQLite" }));
  expect(await screen.findByText("Archivo SQLite", { selector: "p" })).toBeDefined();
  const call = fetchMock.mock.calls.find(([url]) => url === "/api/connections/sqlite");
  expect(call?.[1]?.body).toBeInstanceOf(FormData);
});

test("con MySQL envía su motor y su puerto", async () => {
  const fetchMock = renderWorkspace([]);
  fill();
  fireEvent.click(screen.getByRole("radio", { name: "MySQL" }));
  for (const label of ["Nombre", "Servidor", "Usuario de lectura", "Clave del usuario"]) {
    fireEvent.change(screen.getByLabelText(label), { target: { value: "x" } });
  }
  fireEvent.change(screen.getByRole("textbox", { name: "Base de datos" }), {
    target: { value: "tienda" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Probar conexión" }));
  await screen.findByText("Conexión correcta. Tablas: libros");
  const call = fetchMock.mock.calls.find(([url]) => url === "/api/connections/test");
  expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({ engine: "mysql", port: 3306 });
});
