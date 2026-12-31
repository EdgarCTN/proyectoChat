import type { Cell, Turn } from "./api";
import { chartData } from "./chart-data";
import { ResultChart } from "./result-chart";

// A medianoche la hora no aporta nada, como en las fechas agrupadas por mes
const MIDNIGHT = /^(\d{4}-\d{2}-\d{2})T00:00:00(\+00:00)?$/;

function format(cell: Cell) {
  return cell === null ? "Sin valor" : String(cell).replace(MIDNIGHT, "$1");
}

export function TurnView({ turn }: { turn: Turn }) {
  const { question, sql, explanation, columns, rows, truncated } = turn;
  const chart = columns && rows && !truncated ? chartData(columns, rows) : null;

  return (
    <article className="space-y-3 border-t border-border pt-4">
      <h3 className="font-semibold break-words">{question}</h3>
      <p>{explanation}</p>
      {sql && (
        <pre className="rounded-md border border-border p-3 text-sm break-words whitespace-pre-wrap">
          <code>{sql}</code>
        </pre>
      )}
      {sql && !rows && (
        <p className="text-sm text-muted">El historial no guarda las filas del resultado.</p>
      )}
      {sql && rows?.length === 0 && <p className="text-muted">La consulta no devolvió filas.</p>}
      {chart && columns && (
        <ResultChart {...chart} category={columns[0] ?? ""} measure={columns[1] ?? ""} />
      )}
      {columns && rows && rows.length > 0 && (
        <div
          role="region"
          aria-label={`Resultado de: ${question}`}
          tabIndex={0}
          className="max-h-96 overflow-auto focus-visible:outline-2 focus-visible:outline-primary"
        >
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Resultado de la consulta</caption>
            <thead>
              <tr>
                {columns.map((column, index) => (
                  <th key={index} scope="col" className="border-b border-border px-2 py-1">
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {row.map((cell, index) => (
                    <td key={index} className="border-b border-border px-2 py-1">
                      {format(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {truncated && (
        <p className="text-sm text-muted">Solo se muestran las primeras {rows?.length} filas.</p>
      )}
    </article>
  );
}
