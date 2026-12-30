"""What the UI generates has to work. Here a generated project is compiled by dbt itself."""

import yaml
from builders import SILVER, project

from dbt_framework.core.boundaries import boundary_problems
from dbt_framework.core.gold_scaffold import NewProject, generate_project, problems_with
from dbt_framework.core.query_starter import draft_query, related_models
from dbt_framework.core.source_scaffold import ColumnSpec, TableSpec, generate_source_files
from dbt_framework.core.source_scaffold import problems_with as table_problems
from dbt_framework.resources import read_all
from dbt_framework.shell.onboarding import from_request, to_request
from dbt_framework.shell.projects import compile_project

NEW = NewProject(project("gold_care", "silver"), (SILVER,), "silver.product", "product_overview")


def test_a_generated_gold_project_compiles_and_keeps_to_its_layer(tmp_path):
    for path, content in generate_project(NEW, read_all("shared_macros")).items():
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
    compiled = compile_project(tmp_path)
    assert [m.name for m in compiled.interface.models] == ["product_overview"]
    assert boundary_problems(compiled.manifest, compiled.settings) == ()


def test_a_gold_project_needs_a_proper_name_and_a_new_one():
    assert problems_with(NEW, ()) == ()
    assert problems_with(NEW, (NEW.project,)) == ("gold_care already exists.",)
    wrong = NewProject(project("Care", "silver"), (SILVER,), "silver.product", "product_overview")
    assert "must start with gold_" in problems_with(wrong, ())[0]


def test_a_request_to_the_worker_keeps_every_answer():
    assert from_request(to_request(NEW), (SILVER,)) == NEW


def test_a_domain_project_may_not_read_gold():
    crossing = NewProject(project("gold_care", "silver", "gold_sales"), (SILVER,), "silver.product", "overview")
    assert problems_with(crossing, ()) == ("A domain project reads only Silver.",)


def test_a_source_table_becomes_the_four_silver_steps():
    spec = TableSpec("wms", "supplier", "supplier", "full_copy", "A supplier.", (
        ColumnSpec("supplier_code", "varchar", "Code.", is_key=True),
        ColumnSpec("lead_time_days", "number(38,0)", "Days.")))
    files = generate_source_files(spec)
    assert table_problems(spec) == ()
    assert set(files) == {
        "models/staging/wms/stg_wms__supplier.sql", "models/entities/wms_supplier.sql",
        "snapshots/wms_supplier_snapshot.yml", "models/published/supplier.sql",
        "models/published/supplier_history.sql", "models/published/supplier.yml"}
    assert "latest_copy" in files["models/entities/wms_supplier.sql"]
    assert [m["name"] for m in yaml.safe_load(files["models/published/supplier.yml"])["models"]] == [
        "supplier", "supplier_history"]


def test_only_joins_that_keep_the_row_count_are_offered():
    assert related_models((SILVER,), "silver.order_line") == ("silver.product", "silver.product_history")
    assert related_models((SILVER,), "silver.product") == ("silver.product_history",)


def test_a_draft_joins_history_at_the_chosen_moment():
    sql = draft_query((SILVER,), "silver.order_line", ("silver.product_history",), "ordered_at")
    assert "{{ as_at('product_history', 'order_line.ordered_at') }}" in sql
    assert "where not order_line.is_deleted" in sql
    assert "valid_from" not in sql
