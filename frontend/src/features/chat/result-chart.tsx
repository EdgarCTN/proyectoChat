import { Bar, BarChart, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { Point } from "./chart-data";

type Props = { points: Point[]; isTime: boolean; category: string; measure: string };

const short = (label: string) => (label.length > 14 ? `${label.slice(0, 13)}…` : label);
const day = (label: string) => label.slice(0, 10);
const axis = { fontSize: 12, fill: "currentColor" };
const color = "var(--color-primary)";
const box = { background: "var(--background)", borderColor: "var(--border)" };

export function ResultChart({ points, isTime, category, measure }: Props) {
  // Las barras horizontales dejan leer los nombres en pantallas angostas
  const height = isTime ? 260 : points.length * 32 + 40;

  return (
    <figure>
      <figcaption className="text-sm text-muted">
        Gráfico de {measure} por {category}. Los mismos datos están en la tabla.
      </figcaption>
      {/* La tabla es la versión accesible, así que el dibujo se oculta a los lectores */}
      <div aria-hidden="true" className="mt-2">
        <ResponsiveContainer width="100%" height={height} initialDimension={{ width: 320, height }}>
          {isTime ? (
            <LineChart data={points} accessibilityLayer={false} margin={{ left: 0, right: 16 }}>
              <XAxis dataKey="label" tick={axis} tickFormatter={day} minTickGap={16} />
              <YAxis tick={axis} width={64} />
              <Tooltip contentStyle={box} labelFormatter={(label) => day(String(label))} />
              <Line dataKey="value" name={measure} stroke={color} isAnimationActive={false} />
            </LineChart>
          ) : (
            <BarChart data={points} layout="vertical" accessibilityLayer={false}>
              <XAxis type="number" tick={axis} />
              <YAxis type="category" dataKey="label" tick={axis} tickFormatter={short} width={104} />
              <Tooltip contentStyle={box} />
              <Bar dataKey="value" name={measure} fill={color} isAnimationActive={false} />
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
