"use client";

import { useQuery } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { fetchHealth } from "./api";

type State = "checking" | "ok" | "down" | "unknown";

const labels: Record<State, string> = {
  checking: "Comprobando",
  ok: "Conectada",
  down: "Sin conexión",
  unknown: "Sin datos",
};

const colors: Record<State, string> = {
  checking: "text-muted",
  ok: "text-success",
  down: "text-danger",
  unknown: "text-muted",
};

export function ConnectionStatus() {
  const { data, isError, isFetching, refetch } = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    retry: false,
  });

  let api: State = "checking";
  let database: State = "checking";
  if (!isFetching && isError) {
    api = "down";
    database = "unknown";
  } else if (!isFetching && data) {
    api = "ok";
    database = data.database === "ok" ? "ok" : "down";
  }

  const rows = [
    { name: "API", state: api },
    { name: "Base de datos", state: database },
  ];

  return (
    <section aria-label="Estado de la conexión" className="mt-10">
      <ul aria-live="polite" className="divide-y divide-border border-y border-border">
        {rows.map(({ name, state }) => (
          <li key={name} className="flex justify-between py-4">
            <span>{name}</span>
            <span className={cn("font-medium", colors[state])}>{labels[state]}</span>
          </li>
        ))}
      </ul>
      <Button className="mt-6" disabled={isFetching} onClick={() => void refetch()}>
        Comprobar de nuevo
      </Button>
    </section>
  );
}
