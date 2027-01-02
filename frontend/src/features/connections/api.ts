import { request } from "@/lib/request";

export type Connection = {
  id: number;
  name: string;
  engine: "postgresql" | "mysql" | "sqlite";
  // Los datos de red quedan vacíos en SQLite
  host: string | null;
  port: number | null;
  database: string | null;
  username: string | null;
};
export type NewConnection = {
  name: string;
  engine: "postgresql" | "mysql";
  host: string;
  port: number;
  database: string;
  username: string;
  password: string;
};

export function uploadSqlite(name: string, file: File) {
  const body = new FormData();
  body.set("name", name);
  body.set("file", file);
  // El navegador pone el content-type con su separador
  return request<Connection>("/api/connections/sqlite", { method: "POST", body });
}

const send = <T>(url: string, body: NewConnection) =>
  request<T>(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });

export const fetchConnections = () => request<Connection[]>("/api/connections");

export const testConnection = (body: NewConnection) =>
  send<{ tables: string[] }>("/api/connections/test", body);

export const createConnection = (body: NewConnection) =>
  send<Connection>("/api/connections", body);

export const deleteConnection = (id: number) =>
  request<void>(`/api/connections/${id}`, { method: "DELETE" });
