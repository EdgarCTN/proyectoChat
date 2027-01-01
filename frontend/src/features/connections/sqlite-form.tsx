"use client";

import { useMutation } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SessionExpiredError } from "@/lib/request";

import { uploadSqlite, type Connection } from "./api";

const MAX_BYTES = 20 * 1024 * 1024;

type Props = {
  onSaved: (connection: Connection) => void;
  onCancel: () => void;
  onExpired: () => void;
};

export function SqliteForm({ onSaved, onCancel, onExpired }: Props) {
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const upload = useMutation({
    mutationFn: (chosen: File) => uploadSqlite(name, chosen),
    onSuccess: onSaved,
  });
  const tooLarge = file !== null && file.size > MAX_BYTES;

  useEffect(() => {
    if (upload.error instanceof SessionExpiredError) onExpired();
  }, [upload.error, onExpired]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (file && !tooLarge) upload.mutate(file);
  }

  return (
    <form
      aria-label="Subir SQLite"
      className="space-y-4 rounded-md border border-border p-4"
      onSubmit={submit}
    >
      <p className="text-sm text-muted">
        El archivo se guarda en el servidor hasta que borres la conexión. A Gemini se envían los
        nombres de tablas y columnas, sus tipos, las relaciones y tu pregunta. Nunca filas.
      </p>
      <label className="block text-sm font-medium">
        Nombre
        <Input
          className="mt-1"
          required
          maxLength={60}
          autoComplete="off"
          readOnly={upload.isPending}
          value={name}
          onChange={(event) => {
            upload.reset();
            setName(event.target.value);
          }}
        />
      </label>
      <label className="block text-sm font-medium">
        Archivo SQLite, máximo 20 MB
        <input
          type="file"
          className="mt-1 block w-full text-sm"
          accept=".db,.sqlite,.sqlite3"
          required
          disabled={upload.isPending}
          onChange={(event) => {
            upload.reset();
            setFile(event.target.files?.[0] ?? null);
          }}
        />
      </label>
      <p role="status" className="text-sm">
        {upload.isPending && "Subiendo y revisando el archivo"}
      </p>
      {(tooLarge || upload.isError) && (
        <p role="alert" className="text-sm text-danger">
          {tooLarge ? "El archivo supera el límite de 20 MB." : upload.error?.message}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={upload.isPending || tooLarge}>
          Subir archivo
        </Button>
        <Button variant="outline" disabled={upload.isPending} onClick={onCancel}>
          Cancelar
        </Button>
      </div>
    </form>
  );
}
