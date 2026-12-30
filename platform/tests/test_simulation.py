from dbt_framework.simulation import generated
from dbt_framework.simulation.generated import load
from dbt_framework.simulation.scenario import clock, parse_table, scripted_loads


def test_an_empty_cell_is_a_missing_value():
    assert parse_table("op | seq | name\nI | 1 |") == ({"_op": "I", "_source_seq": "1", "name": None},)


def test_loads_are_numbered_without_gaps():
    assert [item.number for item in scripted_loads()] == list(range(1, len(scripted_loads()) + 1))


def test_a_load_is_the_same_whichever_loads_came_before():
    far_ahead = load(40)
    generated.load.cache_clear()
    load(12)
    assert load(40) == far_ahead


def test_generated_loads_follow_on_from_the_story():
    first = load(len(scripted_loads()) + 1)
    assert {d.unit for d in first.deliveries} == {"shop", "crm", "wms"}
    assert all(d.extracted_at == clock(first.number) for d in first.deliveries)


def test_every_line_belongs_to_the_order_it_arrives_with():
    for number in range(10, 60):
        shop = next(d for d in load(number).deliveries if d.unit == "shop")
        orders = {row["order_id"] for row in shop.tables["sales_order"]}
        assert {row["order_id"] for row in shop.tables["order_line"]} == orders
