from dataclasses import replace

from builders import SILVER, model

from dbt_framework.core.interface import compare, from_sources_yml, to_sources_yml, version_problem


def with_models(*models, version="1.0"):
    return replace(SILVER, models=models, version=version)


OLD = with_models(model("customer", ("customer_id",), customer_id="varchar", city="varchar"))


def test_the_source_file_keeps_everything():
    assert from_sources_yml(to_sources_yml(SILVER)) == SILVER


def test_an_added_column_is_safe():
    new = with_models(model("customer", ("customer_id",), customer_id="varchar", city="varchar", email="varchar"))
    assert [c.is_breaking for c in compare(OLD, new)] == [False]
    assert version_problem(OLD, new) == ""


def test_removals_and_type_changes_are_breaking():
    new = with_models(model("customer", ("customer_id",), customer_id="number(38,0)"))
    assert [c.description for c in compare(OLD, new) if c.is_breaking] == [
        "customer.city was removed", "customer.customer_id changed from varchar to number(38,0)"]


def test_a_breaking_change_needs_a_new_first_number():
    without_customer = with_models()
    assert "customer was removed" in version_problem(OLD, replace(without_customer, version="1.1"))
    assert version_problem(OLD, replace(without_customer, version="2.0")) == ""
