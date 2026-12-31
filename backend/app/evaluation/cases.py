from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    sql: str
    ordered: bool = False


SOLD = "FROM orders o JOIN order_items i ON i.order_id = o.id WHERE o.status = 'completed'"
PRODUCTS = (
    "FROM orders o JOIN order_items i ON i.order_id = o.id "
    "JOIN products p ON p.id = i.product_id WHERE o.status = 'completed'"
)
CUSTOMERS = (
    "FROM customers c JOIN orders o ON o.customer_id = c.id "
    "JOIN order_items i ON i.order_id = o.id WHERE o.status = 'completed'"
)
TOTAL = "sum(i.quantity * i.unit_price)"
IN_2025 = "o.ordered_on BETWEEN '2025-01-01' AND '2025-12-31'"
IN_2026 = "o.ordered_on BETWEEN '2026-01-01' AND '2026-12-31'"

CASES = [
    Case("customers", "¿Cuántos clientes hay?", "SELECT count(*) FROM customers"),
    Case("products", "¿Cuántos productos hay?", "SELECT count(*) FROM products"),
    Case("orders", "¿Cuántos pedidos hay en total?", "SELECT count(*) FROM orders"),
    Case(
        "cancelled",
        "¿Cuántos pedidos están cancelados?",
        "SELECT count(*) FROM orders WHERE status = 'cancelled'",
    ),
    Case(
        "by_status",
        "¿Cuántos pedidos hay en cada estado?",
        "SELECT status, count(*) FROM orders GROUP BY status",
    ),
    Case("revenue", "¿Cuál es el total de ingresos?", f"SELECT {TOTAL} {SOLD}"),
    Case(
        "revenue_2025",
        "¿Cuánto se vendió en soles en 2025?",
        f"SELECT {TOTAL} {SOLD} AND {IN_2025}",
    ),
    Case(
        "revenue_2026",
        "¿Cuáles fueron los ingresos de 2026?",
        f"SELECT {TOTAL} {SOLD} AND {IN_2026}",
    ),
    Case("units", "¿Cuántas unidades se han vendido?", f"SELECT sum(i.quantity) {SOLD}"),
    Case(
        "avg_order",
        "¿Cuál es el importe promedio por pedido completado?",
        f"SELECT {TOTAL} / count(DISTINCT o.id) {SOLD}",
    ),
    Case(
        "customers_city",
        "¿Cuántos clientes hay por ciudad?",
        "SELECT city, count(*) FROM customers GROUP BY city",
    ),
    Case(
        "orders_city",
        "¿Cuántos pedidos hay por ciudad del cliente, contando todos los estados?",
        "SELECT c.city, count(*) FROM customers c JOIN orders o ON o.customer_id = c.id "
        "GROUP BY c.city",
    ),
    Case(
        "revenue_city", "Ingresos por ciudad", f"SELECT c.city, {TOTAL} {CUSTOMERS} GROUP BY c.city"
    ),
    Case(
        "top_city",
        "¿Qué ciudad genera más ingresos?",
        f"SELECT c.city {CUSTOMERS} GROUP BY c.city ORDER BY {TOTAL} DESC LIMIT 1",
    ),
    Case(
        "revenue_category",
        "Ingresos por categoría de producto",
        f"SELECT p.category, {TOTAL} {PRODUCTS} GROUP BY p.category",
    ),
    Case(
        "units_category",
        "¿Cuántas unidades se vendieron por categoría?",
        f"SELECT p.category, sum(i.quantity) {PRODUCTS} GROUP BY p.category",
    ),
    Case(
        "top_units",
        "¿Cuáles son los 5 productos con más unidades vendidas, de mayor a menor?",
        f"SELECT p.name, sum(i.quantity) {PRODUCTS} GROUP BY p.name ORDER BY 2 DESC LIMIT 5",
        ordered=True,
    ),
    Case(
        "top_revenue",
        "Los 3 productos con más ingresos, de mayor a menor",
        f"SELECT p.name, {TOTAL} {PRODUCTS} GROUP BY p.name ORDER BY 2 DESC LIMIT 3",
        ordered=True,
    ),
    Case(
        "least_sold",
        "¿Cuál es el producto con menos unidades vendidas?",
        f"SELECT p.name {PRODUCTS} GROUP BY p.name ORDER BY sum(i.quantity) LIMIT 1",
    ),
    Case(
        "expensive",
        "¿Cuál es el producto más caro y cuánto cuesta?",
        "SELECT name, unit_price FROM products ORDER BY unit_price DESC LIMIT 1",
    ),
    Case(
        "cheap",
        "¿Qué productos cuestan menos de 100 soles?",
        "SELECT name FROM products WHERE unit_price < 100",
    ),
    Case(
        "avg_price_category",
        "Precio promedio de los productos de cada categoría",
        "SELECT category, avg(unit_price) FROM products GROUP BY category",
    ),
    Case(
        "monthly_2025",
        "Ingresos de cada mes de 2025, con el número de mes",
        f"SELECT extract(month FROM o.ordered_on), {TOTAL} {SOLD} AND {IN_2025} GROUP BY 1",
    ),
    Case(
        "orders_year",
        "¿Cuántos pedidos completados hubo en cada año?",
        "SELECT extract(year FROM ordered_on), count(*) FROM orders "
        "WHERE status = 'completed' GROUP BY 1",
    ),
    Case(
        "december",
        "¿Cuántos pedidos se hicieron en diciembre de 2025, contando todos los estados?",
        "SELECT count(*) FROM orders WHERE ordered_on BETWEEN '2025-12-01' AND '2025-12-31'",
    ),
    Case(
        "registered",
        "¿Cuántos clientes se registraron en marzo de 2025?",
        "SELECT count(*) FROM customers WHERE registered_on BETWEEN '2025-03-01' AND '2025-03-31'",
    ),
    Case(
        "lima_revenue",
        "¿Cuánto han comprado en total los clientes de Lima?",
        f"SELECT {TOTAL} {CUSTOMERS} AND c.city = 'Lima'",
    ),
    Case(
        "laptop",
        "¿Cuántas unidades se vendieron del producto Laptop 14?",
        f"SELECT sum(i.quantity) {PRODUCTS} AND p.name = 'Laptop 14'",
    ),
    Case(
        "big_orders",
        "¿Cuántos pedidos completados superan los 5000 soles?",
        f"SELECT count(*) FROM (SELECT o.id {SOLD} GROUP BY o.id HAVING {TOTAL} > 5000) AS big",
    ),
    Case(
        "cancel_rate",
        "¿Qué porcentaje de los pedidos está cancelado, con escala de 0 a 100?",
        "SELECT 100.0 * sum(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) / count(*) "
        "FROM orders",
    ),
    Case(
        "with_cancelled",
        "¿Cuántos clientes distintos tienen algún pedido cancelado?",
        "SELECT count(DISTINCT customer_id) FROM orders WHERE status = 'cancelled'",
    ),
]
