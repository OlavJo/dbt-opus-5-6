"""Break each rule once and see that it is noticed."""

import pytest

from dbt_framework.core.boundaries import boundary_problems

SILVER = {"layer": "silver", "reads_from": []}
GOLD = {"layer": "gold", "reads_from": ["silver"]}


def node(name, step, parents, raw_code="select 1", unit="shop"):
    return {
        "unique_id": f"model.p.{name}", "name": name, "resource_type": "model", "package_name": "p",
        "fqn": ["p", step, unit, name] if step == "staging" else ["p", step, name], "raw_code": raw_code,
        "description": "Something.", "depends_on": {"nodes": parents}, "columns": {},
        "config": {"contract": {"enforced": True}, "meta": {"key": ["id"]}},
    }


def manifest(*nodes):
    return {"metadata": {"project_name": "p"}, "nodes": {n["unique_id"]: n for n in nodes}}


STAGING = node("stg_shop__order", "staging", ["source.p.shop.order"])
OTHER_UNIT = node("stg_crm__account", "staging", ["source.p.crm.account"], unit="crm")
REPORT = node("rejected_rows", "quality", [STAGING["unique_id"], OTHER_UNIT["unique_id"]])


@pytest.mark.parametrize(("extra", "expected"), [
    (node("shop_order", "entities", [STAGING["unique_id"], OTHER_UNIT["unique_id"]]), "of its own unit"),
    (node("order", "published", [STAGING["unique_id"], OTHER_UNIT["unique_id"]]), "only cross references"),
    (node("xref_order", "published", [STAGING["unique_id"]]), "reads only published Silver models"),
    (node("stg_shop__line", "staging", ["source.p.shop.line"]), "rejected_rows.sql"),
    (node("order", "published", [STAGING["unique_id"]], "select * from other_db.published.t"), "instead of the table"),
])
def test_silver_rules(extra, expected):
    [problem] = boundary_problems(manifest(STAGING, OTHER_UNIT, REPORT, extra), SILVER)
    assert expected in problem


def test_a_silver_project_that_keeps_the_rules():
    assert boundary_problems(manifest(STAGING, OTHER_UNIT, REPORT), SILVER) == ()


def test_gold_reads_only_what_it_lists():
    model = node("sales", "published", ["source.p.silver.order", "source.p.gold_other.thing"])
    [problem] = boundary_problems(manifest(model), GOLD)
    assert "reads gold_other" in problem


def test_a_domain_project_may_not_list_another_gold_project():
    [problem] = boundary_problems(manifest(), {"layer": "gold", "reads_from": ["silver", "gold_sales"]})
    assert "Use layer cross_domain" in problem


def test_a_table_name_in_a_comment_is_harmless():
    model = node("sales", "published", ["source.p.silver.order"], "-- from old.sales\nselect 1")
    assert boundary_problems(manifest(model), GOLD) == ()
