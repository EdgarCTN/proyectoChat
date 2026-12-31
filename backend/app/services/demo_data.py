import random
from datetime import date, timedelta
from decimal import Decimal

from app.models import Base, Customer, Order, OrderItem, Product

FIRST_NAMES = ["Ana", "Luis", "Rosa", "Carlos", "Elena", "Jorge", "Lucía", "Mario"]
LAST_NAMES = ["Quispe", "Flores", "Rojas", "Torres", "Vargas", "Salazar", "Huamán", "Paredes"]
CITIES = ["Lima", "Arequipa", "Trujillo", "Cusco", "Piura", "Chiclayo"]
PRODUCTS = {
    "Computación": [("Laptop 14", "2499.90"), ("Monitor 24", "699.00"), ("Teclado", "89.90")],
    "Accesorios": [("Mouse", "49.90"), ("Mochila", "129.00"), ("Audífonos", "199.50")],
    "Hogar": [("Cafetera", "249.00"), ("Licuadora", "179.90"), ("Ventilador", "139.00")],
    "Oficina": [("Silla", "459.00"), ("Escritorio", "589.00"), ("Lámpara", "79.90")],
}
# Fechas fijas para que las preguntas de evaluación den siempre el mismo resultado
FIRST_DAY = date(2025, 1, 1)
LAST_DAY = date(2026, 12, 30)


def build_demo_data(seed: int = 42) -> list[list[Base]]:
    """Devuelve los datos agrupados en el orden en que deben insertarse."""
    rng = random.Random(seed)
    days = (LAST_DAY - FIRST_DAY).days

    customers = [
        Customer(
            id=i,
            name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            city=rng.choice(CITIES),
            registered_on=FIRST_DAY + timedelta(days=rng.randrange(180)),
        )
        for i in range(1, 121)
    ]
    catalog = [(category, *item) for category, items in PRODUCTS.items() for item in items]
    products = [
        Product(id=i, category=category, name=name, unit_price=Decimal(price))
        for i, (category, name, price) in enumerate(catalog, start=1)
    ]

    orders: list[Order] = []
    items: list[OrderItem] = []
    for order_id in range(1, 1501):
        customer = rng.choice(customers)
        first_possible = (customer.registered_on - FIRST_DAY).days
        orders.append(
            Order(
                id=order_id,
                customer_id=customer.id,
                ordered_on=FIRST_DAY + timedelta(days=rng.randint(first_possible, days)),
                status="cancelled" if rng.random() < 0.08 else "completed",
            )
        )
        for product in rng.sample(products, rng.randint(1, 4)):
            items.append(
                OrderItem(
                    id=len(items) + 1,
                    order_id=order_id,
                    product_id=product.id,
                    quantity=rng.randint(1, 3),
                    unit_price=product.unit_price,
                )
            )
    return [customers, products, orders, items]
