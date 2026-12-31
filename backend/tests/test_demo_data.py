from app.services.demo_data import LAST_DAY, build_demo_data


def test_demo_data_is_repeatable_and_consistent() -> None:
    customers, products, orders, items = build_demo_data()
    again = build_demo_data()

    assert [o.ordered_on for o in orders] == [o.ordered_on for o in again[2]]
    assert (len(customers), len(products), len(orders)) == (120, 12, 1500)
    registered = {c.id: c.registered_on for c in customers}
    assert all(registered[o.customer_id] <= o.ordered_on <= LAST_DAY for o in orders)
    assert {i.order_id for i in items} == {o.id for o in orders}
