"use client";

import { useMutation } from "@tanstack/react-query";
import { useEffect, useState, type ComponentProps, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SessionExpiredError } from "@/lib/request";

import { createConnection, testConnection, type Connection, type NewConnection } from "./api";

const EMPTY = { name: "", host: "", port: "", database: "", username: "", password: "" };
type Values = typeof EMPTY;

// Repiten las reglas del servidor para que el navegador señale el campo
const FIELDS: { key: keyof Values; label: string; props: ComponentProps<"input"> }[] = [
  { key: "name", label: "Nombre", props: { maxLength: 60 } },
  {
    key: "host",
    label: "Servidor",
    props: {
      maxLength: 255,
      pattern: "[A-Za-z0-9._:\\-]+",
      title: "Nombre o IP, sin espacios ni barras",
      placeholder: "host.docker.internal",
    },
  },
  { key: "port", label: "Puerto", props: { type: "number", min: 1, max: 65535 } },
  { key: "database", label: "Base de datos", props: { maxLength: 63, pattern: "[^=\\/]+" } },
  { key: "username", label: "Usuario de lectura", props: { maxLength: 63 } },
  {
    key: "password",
    label: "Clave del usuario",
    // Evita que el navegador complete con la clave de esta aplicación
    props: { type: "password", maxLength: 128, autoComplete: "new-password" },
  },
];

type Props = {
  engine: NewConnection["engine"];
  onSaved: (connection: Connection) => void;
  onCancel: () => void;
  onExpired: () => void;
};

export function ConnectionForm({ engine, onSaved, onCancel, onExpired }: Props) {
  const [values, setValues] = useState(() => ({
    ...EMPTY,
    port: engine === "mysql" ? "3306" : "5432",
  }));
  const body = (): NewConnection => ({ ...values, engine, port: Number(values.port) });
  const test = useMutation({ mutationFn: () => testConnection(body()) });
  const save = useMutation({ mutationFn: () => createConnection(body()), onSuccess: onSaved });

  const expired = [test.error, save.error].some((error) => error instanceof SessionExpiredError);
  useEffect(() => {
    if (expired) onExpired();
  }, [expired, onExpired]);

  const busy = test.isPending || save.isPending;
  const error = test.error ?? save.error;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const button = (event.nativeEvent as SubmitEvent).submitter;
    test.reset();
    save.reset();
    if (button?.getAttribute("value") === "test") test.mutate();
    else save.mutate();
  }

  return (
    <form
      aria-label="Nueva conexión"
      className="space-y-4 rounded-md border border-border p-4"
      onSubmit={submit}
    >
      <p className="text-sm text-muted">
        {engine === "mysql" ? "MySQL 8" : "PostgreSQL"}, con un usuario de solo lectura. A Gemini se envían los nombres de tablas
        y columnas, sus tipos, las relaciones y tu pregunta. Nunca filas ni credenciales.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        {FIELDS.map(({ key, label, props }) => (
          <label key={key} className="block text-sm font-medium">
            {label}
            <Input
              className="mt-1"
              required
              autoComplete="off"
              {...props}
              readOnly={busy}
              value={values[key]}
              onChange={(event) => {
                // Un resultado anterior ya no corresponde a los datos nuevos
                test.reset();
                save.reset();
                setValues({ ...values, [key]: event.target.value });
              }}
            />
          </label>
        ))}
      </div>
      <p role="status" className="text-sm break-words text-success">
        {busy && "Conectando con la base"}
        {test.isSuccess && `Conexión correcta. Tablas: ${test.data.tables.join(", ")}`}
      </p>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error.message}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" value="save" disabled={busy}>
          Guardar conexión
        </Button>
        <Button type="submit" value="test" variant="outline" disabled={busy}>
          Probar conexión
        </Button>
        <Button variant="outline" disabled={busy} onClick={onCancel}>
          Cancelar
        </Button>
      </div>
    </form>
  );
}
