"""What the UI generates has to work. Here a generated project is compiled by dbt itself."""

import yaml
from builders import SILVER, project

from dbt_framework.core.boundaries import boundary_problems
from dbt_framework.core.definition import definition_of, definitions_from, steps_to
from dbt_framework.core.gold_scaffold import (
    NewProject,
    generate_project,
    layer_for,
    problems_with,
    problems_with_model,
    projects_that_can_hold,
    write_model,
)
from dbt_framework.core.model_draft import Draft, columns_at_first, columns_offered, describe_draft, draft_query
from dbt_framework.core.source_scaffold import ColumnSpec, TableSpec, generate_source_files
from dbt_framework.core.source_scaffold import problems_with as table_problems
from dbt_framework.resources import read_all
from dbt_framework.shell.onboarding import from_request, to_request
from dbt_framework.shell.projects import compile_project

PRODUCTS = Draft("silver.product", columns=("product.sku", "product.unit_price"))


def written(draft=PRODUCTS):
    model = describe_draft((SILVER,), draft, "product_overview", "Every product.", {})
    return write_model(model, draft_query((SILVER,), draft), draft.is_summary)


NEW = NewProject(project("gold_care", "silver"), (SILVER,), written())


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
    wrong = NewProject(project("Care", "silver"), (SILVER,), written())
    assert "must start with gold_" in problems_with(wrong, ())[0]


def test_a_request_to_the_worker_keeps_every_answer():
    assert from_request(to_request(NEW), (SILVER,)) == NEW


def test_a_domain_project_may_not_read_gold():
    crossing = NewProject(project("gold_care", "silver", "gold_sales"), (SILVER,), written())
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


def test_a_table_can_only_go_where_its_data_may_be_read():
    crossing = "select * from {{ source('gold_sales', 'net_sales') }}"
    sales, trading = project("gold_sales", "silver"), project("gold_trading", "gold_sales", layer="cross_domain")
    assert (layer_for(written().sql), layer_for(crossing)) == ("gold", "cross_domain")
    assert projects_that_can_hold(crossing, (sales, trading)) == (trading,)
    assert problems_with_model(written(), trading) == ("gold_trading does not read silver.",)
    assert problems_with_model(written(), project("silver", layer="silver"))


def test_replacing_a_table_may_not_break_its_readers():
    sales, wide = project("gold_sales", "silver"), written().published
    narrow = written(Draft("silver.product", columns=("product.sku",)))
    assert problems_with_model(narrow, sales, wide) == ()
    assert "gold_trading would lose columns" in problems_with_model(narrow, sales, wide, ("gold_trading",))[0]


def test_the_description_and_the_file_agree():
    model = describe_draft((SILVER,), Draft("silver.product", columns=("product.sku",)), "skus", 'Say "hi".', {})
    assert write_model(model, "select 1", False).published == model


def test_a_summary_may_have_an_empty_group():
    assert "not_null" in written().yml
    assert "not_null" not in written(Draft("silver.order_line", columns=("order_line.sku",),
                                                 is_summary=True)).yml


def test_the_steps_to_a_table_are_followed_through_its_project():
    manifest = {"nodes": {
        "model.p.sales": _node("sales", "table", ["model.p.priced"], contract={"enforced": True}),
        "model.p.priced": _node("priced", "view", ["source.p.silver.order_line"]),
        "model.p.other": _node("other", "table", ["model.p.priced"]),
        "test.p.t": {"resource_type": "test", "name": "t"}}}
    found = definitions_from(manifest, {"models/sales.yml": "the yml"})
    steps = steps_to("sales", found)
    assert [step.model for step in steps] == ["sales", "priced"]
    assert (steps[0].has_contract, steps[0].yml_text) == (True, "the yml")
    assert steps[1].built_from == ("silver.order_line",)
    assert definition_of(written()).built_from == ("silver.product",)


def _node(name, kind, parents, **config):
    return {"resource_type": "model", "name": name, "original_file_path": f"models/{name}.sql", "raw_code": "select 1",
            "patch_path": f"p://models/{name}.yml", "config": {"materialized": kind} | config,
            "depends_on": {"nodes": parents}}


def test_generated_columns_at_first_leave_out_housekeeping():
    offered = columns_offered((SILVER,), "silver.product", ())
    assert columns_at_first(offered) == ("product.sku", "product.unit_price")
