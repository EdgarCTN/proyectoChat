"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { request, SessionExpiredError } from "@/lib/request";

type Report = {
  model: string;
  total: number;
  correct: number;
  average_seconds: number;
  max_seconds: number;
  cases: { id: string; question: string; status: string; seconds: number; sql: string | null }[];
};

const LABELS: Record<string, string> = {
  correct: "Acierto",
  wrong: "Resultado distinto",
  rejected: "Rechazada por el validador",
  failed: "Falló al ejecutar",
  no_sql: "Sin SQL",
};

const count = (total: number, one: string, many: string) => `${total} ${total === 1 ? one : many}`;

function Reports() {
  const client = useQueryClient();
  const reports = useQuery({
    queryKey: ["evaluation"],
    queryFn: () => request<Report[]>("/api/evaluation"),
    retry: false,
  });
  const expired = reports.error instanceof SessionExpiredError;
  useEffect(() => {
    if (expired) client.setQueryData(["current-user"], null);
  }, [expired, client]);

  if (reports.isPending) return <p className="text-muted">Cargando la evaluación</p>;
  if (reports.isError) {
    return (
      <p role="alert" className="text-danger">
        {reports.error.message}
      </p>
    );
  }
  if (reports.data.length === 0) {
    return <p className="text-muted">Todavía no hay resultados de evaluación.</p>;
  }

  return reports.data.map((report) => (
    <article key={report.model} className="space-y-2">
      <h3 className="font-semibold break-words">{report.model}</h3>
      <p>
        {count(report.correct, "acierto", "aciertos")} y{" "}
        {count(report.cases.length - report.correct, "error", "errores")} en {report.cases.length} de{" "}
        {report.total} preguntas.
      </p>
      <p>
        Tiempo medio: {report.average_seconds} s. Máximo: {report.max_seconds} s.
      </p>
      <p className="text-sm text-muted">
        Conjunto fijo de preguntas, no es una precisión general. Los fallos del proveedor de IA no
        se cuentan.
      </p>
      <ul>
        {report.cases.map((item) => (
          <li key={item.id} className="border-t border-border py-2 text-sm">
            <details>
              <summary className="cursor-pointer">
                <span className={item.status === "correct" ? undefined : "text-danger"}>
                  {LABELS[item.status] ?? item.status}
                </span>
                , {item.seconds} s: {item.question}
              </summary>
              <pre className="mt-2 break-words whitespace-pre-wrap">
                <code>{item.sql ?? "No se generó SQL."}</code>
              </pre>
            </details>
          </li>
        ))}
      </ul>
    </article>
  ));
}

export function EvaluationPanel() {
  const [visible, setVisible] = useState(false);

  return (
    <section aria-label="Evaluación" className="mt-8 space-y-4 border-t border-border pt-4">
      <h2 className="sr-only">Evaluación</h2>
      <Button
        variant="outline"
        size="sm"
        aria-expanded={visible}
        onClick={() => setVisible(!visible)}
      >
        {visible ? "Ocultar evaluación" : "Ver evaluación"}
      </Button>
      {visible && <Reports />}
    </section>
  );
}
