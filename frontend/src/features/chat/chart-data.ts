import type { Cell } from "./api";

export type Point = { label: string; value: number };

const MAX_POINTS = 30;
const ISO_DATE = /^\d{4}-\d{2}/;

// Solo se grafica una categoría con un número; con más columnas se mezclarían unidades
export function chartData(columns: string[], rows: Cell[][]) {
  if (columns.length !== 2 || rows.length < 2 || rows.length > MAX_POINTS) return null;
  const points: Point[] = [];
  for (const [label, value] of rows) {
    if (typeof label !== "string" || typeof value !== "number") return null;
    points.push({ label, value });
  }
  // Etiquetas repetidas indican que falta una columna para distinguirlas
  if (new Set(points.map((point) => point.label)).size !== points.length) return null;
  const isTime = points.every((point) => ISO_DATE.test(point.label));
  if (isTime) points.sort((a, b) => a.label.localeCompare(b.label));
  return { points, isTime };
}
