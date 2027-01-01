import { request } from "@/lib/request";

export type Connection = {
  id: number;
  name: string;
  host: string;
  port: number;
  database: string;
  username: string;
};
export type NewConnection = Omit<Connection, "id"> & { password: string };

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
