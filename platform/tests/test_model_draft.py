"""What the Build a model page writes for an analyst."""

from builders import SILVER

from dbt_framework.core.model_draft import (
    Calculation,
    Draft,
    calculations_offered,
    columns_for,
    columns_offered,
    describe_draft,
    draft_query,
    keep_choice,
    problems_with_draft,
    related_models,
    runnable,
)

LINE = ("order_line.order_id", "order_line.line_no")
SUMMARY = Draft("silver.order_line", columns=("order_line.sku",), is_summary=True, calculations=(
    Calculation("lines", "count", "order_line.line_no"),
    Calculation("double", "formula", "sum(order_line.line_no * 2)")))


def test_only_joins_that_keep_the_row_count_are_offered():
    assert related_models((SILVER,), "silver.order_line") == ("silver.product", "silver.product_history")
    assert related_models((SILVER,), "silver.product") == ("silver.product_history",)


def test_a_draft_joins_history_at_the_chosen_moment():
    sql = draft_query((SILVER,), Draft("silver.order_line", ("silver.product_history",), "ordered_at",
                                       (*LINE, "product_history.category")))
    assert "{{ as_at('product_history', 'order_line.ordered_at') }}" in sql
    assert "where not order_line.is_deleted" in sql
    assert "{{" not in runnable(sql, "demo_{}".format)


def test_a_summary_groups_by_its_columns():
    sql = draft_query((SILVER,), SUMMARY)
    assert "count(order_line.line_no) as lines" in sql
    assert "sum(order_line.line_no * 2) as double" in sql
    assert sql.endswith("group by\n    order_line.sku\n")
    model = describe_draft((SILVER,), SUMMARY, "by_sku", "Lines by product.", {"lines": "number(18,0)"})
    assert model.key == ("sku",)
    assert [(c.name, c.data_type) for c in model.columns][:2] == [("sku", "varchar"), ("lines", "number(18,0)")]


def test_a_new_table_brings_its_columns_and_removed_ones_stay_away():
    before = columns_offered((SILVER,), "silver.order_line", ())
    after = columns_offered((SILVER,), "silver.order_line", ("silver.product",))
    assert keep_choice(LINE, tuple(before), after) == (*LINE, "product.unit_price")
    assert keep_choice((*LINE, "product.unit_price"), tuple(after), before) == LINE


def test_rows_must_stay_tellable_apart():
    problems = problems_with_draft((SILVER,), Draft("silver.order_line", columns=("order_line.sku",)))
    assert problems == ("Keep order_line.order_id and order_line.line_no, because that is what tells the rows apart.",)
    assert problems_with_draft((SILVER,), SUMMARY) == ()


def test_a_formula_cannot_smuggle_in_dbt_code():
    for formula in ("{{ run_query('drop') }}", "1; drop table x", "1 -- the rest", ""):
        draft = Draft("silver.order_line", columns=LINE, calculations=(Calculation("a", "formula", formula),))
        assert problems_with_draft((SILVER,), draft)


def test_only_calculations_that_can_work_are_offered():
    offered = columns_offered((SILVER,), "silver.order_line", ())
    assert calculations_offered(is_summary=False) == ("formula",)
    assert columns_for("sum", offered) == ("order_line.line_no",)
    assert "order_line.sku" in columns_for("count", offered)


def test_two_columns_cannot_share_a_name():
    draft = Draft("silver.order_line", columns=LINE, calculations=(Calculation("line_no", "sum", LINE[1]),))
    assert problems_with_draft((SILVER,), draft) == ("Two columns are called line_no. Rename one.",)
