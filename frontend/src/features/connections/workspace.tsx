"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { ChatPanel } from "@/features/chat/chat-panel";
import { SessionExpiredError } from "@/lib/request";

import { deleteConnection, fetchConnections, type Connection } from "./api";
import { ConnectionForm } from "./connection-form";
import { SqliteForm } from "./sqlite-form";

const listKey = ["chat", "connections"];
const KINDS = { postgresql: "PostgreSQL", mysql: "MySQL", sqlite: "Archivo SQLite" };

export function Workspace() {
  const client = useQueryClient();
  const [selected, setSelected] = useState<number | null>(null);
  const [adding, setAdding] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [kind, setKind] = useState<Connection["engine"]>("postgresql");
  const connections = useQuery({ queryKey: listKey, queryFn: fetchConnections, retry: false });
  const current = connections.data?.find(({ id }) => id === selected);

  const remove = useMutation({
    mutationFn: deleteConnection,
    onSuccess: (_, id) => {
      client.setQueryData<Connection[]>(listKey, (list) => list?.filter((item) => item.id !== id));
      client.removeQueries({ queryKey: ["chat", "conversations", id] });
      choose(null);
    },
  });

  // Sin usuario, el panel de acceso vuelve a pedir el ingreso
  const expire = useCallback(() => client.setQueryData(["current-user"], null), [client]);
  const expired = [connections.error, remove.error].some(
    (error) => error instanceof SessionExpiredError,
  );
  useEffect(() => {
    if (expired) expire();
  }, [expired, expire]);

  function choose(id: number | null) {
    setSelected(id);
    setConfirming(false);
    remove.reset();
  }

  function saved(connection: Connection) {
    client.setQueryData<Connection[]>(listKey, (list = []) => [...list, connection]);
    void client.invalidateQueries({ queryKey: listKey });
    setAdding(false);
    choose(connection.id);
  }

  return (
    <>
      <section aria-label="Base de datos" className="mt-8 space-y-3">
        <div className="flex flex-wrap items-end gap-3">
          <label className="block min-w-0 grow text-sm font-medium">
            Base de datos
            <select
              className="mt-1 h-10 w-full rounded-md border border-border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-primary"
              value={selected ?? ""}
              disabled={remove.isPending}
              onChange={(event) => choose(event.target.value ? Number(event.target.value) : null)}
            >
              <option value="">Demo de ventas</option>
              {connections.data?.map(({ id, name }) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          {!adding && (
            <Button variant="outline" onClick={() => setAdding(true)}>
              Agregar conexión
            </Button>
          )}
          {current && !confirming && (
            <Button variant="outline" onClick={() => setConfirming(true)}>
              Borrar conexión
            </Button>
          )}
        </div>
        {current && (
          <p className="text-sm break-words text-muted">
            {current.engine === "sqlite"
              ? "Archivo SQLite"
              : `${current.username} en ${current.host}:${current.port}, base ${current.database}`}
          </p>
        )}
        {connections.isError && (
          <p role="alert" className="text-sm text-danger">
            No se pudieron cargar tus conexiones. {connections.error.message}
          </p>
        )}
        {current && confirming && (
          <div role="group" aria-label="Confirmar borrado" className="space-y-3">
            <p className="text-sm">
              Se borrarán la conexión {current.name} y sus conversaciones.{" "}
              {current.engine === "sqlite"
                ? "También la copia del archivo guardada en el servidor."
                : "Tu base no se modifica."}
            </p>
            <div className="flex flex-wrap gap-3">
              <Button disabled={remove.isPending} onClick={() => remove.mutate(current.id)}>
                Sí, borrar
              </Button>
              <Button variant="outline" disabled={remove.isPending} onClick={() => choose(current.id)}>
                Conservar
              </Button>
            </div>
          </div>
        )}
        {remove.isError && (
          <p role="alert" className="text-sm text-danger">
            {remove.error.message}
          </p>
        )}
        {adding && (
          <>
            <fieldset className="flex flex-wrap gap-4 text-sm">
              <legend className="mb-1 font-medium">Tipo de base</legend>
              {(["postgresql", "mysql", "sqlite"] as const).map((value) => (
                <label key={value} className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="kind"
                    checked={kind === value}
                    onChange={() => setKind(value)}
                  />
                  {KINDS[value]}
                </label>
              ))}
            </fieldset>
            {kind === "sqlite" ? (
              <SqliteForm onSaved={saved} onCancel={() => setAdding(false)} onExpired={expire} />
            ) : (
              <ConnectionForm
                // La clave reinicia el puerto al cambiar de motor
                key={kind}
                engine={kind}
                onSaved={saved}
                onCancel={() => setAdding(false)}
                onExpired={expire}
              />
            )}
          </>
        )}
      </section>
      {/* La clave reinicia el chat para no mezclar conversaciones de bases distintas */}
      <ChatPanel key={selected ?? "demo"} connectionId={selected} />
    </>
  );
}
