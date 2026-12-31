import { expect, test } from "vitest";

import { chartData } from "./chart-data";

test("grafica categorías y ordena las fechas", () => {
  expect(chartData(["city", "total"], [["Lima", 2], ["Cusco", 1]])?.isTime).toBe(false);
  const months = chartData(["month", "total"], [["2025-02-01", 2], ["2025-01-01", 1]]);
  expect(months?.points.map((point) => point.value)).toEqual([1, 2]);
});

test("no grafica resultados que no lo permiten", () => {
  expect(chartData(["total"], [[1500]])).toBeNull();
  expect(chartData(["city", "total"], [["Lima", 2]])).toBeNull();
  expect(chartData(["city", "total"], [["Lima", null], ["Cusco", 1]])).toBeNull();
  expect(chartData(["city", "total"], [["Lima", 2], ["Lima", 1]])).toBeNull();
});
