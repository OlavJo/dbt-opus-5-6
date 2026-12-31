"""Open every page on the offline platform. Slow (a few minutes), so it runs with 'pytest -m ui'."""

import os

import pytest

pytestmark = pytest.mark.ui
PAGES = ("home", "attention", "loads", "runs", "catalogue", "follow", "build_model", "new_source", "guide",
         "simulator", "regression")


@pytest.fixture(scope="module")
def platform():
    """Loads 1 to 4, so that there is history to follow and something that needs attention."""
    os.environ["FRAMEWORK_OFFLINE"] = "1"
    import common
    import offline
    from dbt_framework.shell.worker import submit
    session = common.get_session()
    for _ in range(4):
        submit(session, common.DEMO, offline.run_worker, "next_load", "UI test")
    return common


@pytest.fixture
def open_page(platform, monkeypatch):
    import streamlit as st
    from streamlit.delta_generator import DeltaGenerator
    from streamlit.testing.v1 import AppTest
    # Links need the whole app around them. Each page is opened on its own here.
    monkeypatch.setattr(st, "page_link", lambda *_, **__: None)
    monkeypatch.setattr(DeltaGenerator, "page_link", lambda *_, **__: None)
    return lambda name: AppTest.from_file(f"../ui/views/{name}.py", default_timeout=60).run()


@pytest.mark.parametrize("name", PAGES)
def test_page_opens(open_page, name):
    page = open_page(name)
    assert not page.exception
    assert page.title


def test_a_decision_needs_a_reason_and_closes_the_item(open_page, platform):
    platform.refresh()
    before = [item.key for item in platform.open_items()]
    page = open_page("attention")
    page.button[0].click().run()
    assert "Give a reason" in page.error[0].value
    page.text_input[0].set_value("Known test record").run()
    page.button[0].click().run()
    assert [item.key for item in platform.open_items()] == before[1:]


def test_a_draft_can_be_shaped_and_saved_as_a_new_project(open_page):
    page = open_page("build_model")
    page.multiselect(key="keep.related").set_value(["silver.product"]).run()
    assert "product.product_name" in page.multiselect(key="keep.columns").value
    page.toggle(key="keep.summary").set_value(True)
    page.multiselect(key="keep.columns").set_value(["order_line.sku"])
    page.button[[b.label for b in page.button].index("Add a calculation")].click().run()
    page.text_input(key="keep.calculation.1.name").set_value("lines").run()
    for key, value in (("name", "lines_by_product"), ("description", "Lines sold."), ("project", "gold_care"),
                       ("title", "Care"), ("owner", "Care team"), ("purpose", "Who needs help?")):
        page.text_input(key=f"keep.{key}").set_value(value)
    page.run()
    assert not page.exception
    assert "group by\n    order_line.sku" in page.code[0].value
    assert "Create the project and build it" in [button.label for button in page.button]


def test_after_saving_the_page_shows_the_table_that_was_built(open_page, platform):
    from dbt_framework.shell.database import query
    last = query(platform.get_session(), f"select request_id from {platform.DEMO.ops}.run_request "
                                         "where status = 'done' and kind = 'next_load' limit 1")[0]
    page = open_page("build_model")
    page.session_state["last_request"] = last["request_id"]
    page.session_state["saved_draft"] = {"project": "gold_sales", "model": "fct_order_line", "files": {}}
    page.run()
    assert not page.exception
    assert "gold_sales.fct_order_line is ready" in page.success[0].value


def test_the_catalogue_shows_how_a_table_is_made(open_page):
    page = open_page("catalogue")
    page.button(key="open gold_sales.fct_order_line").click().run()
    assert not page.exception
    assert any("source('gold_sales', 'fct_order_line')" in code.value for code in page.code)


def test_the_simulator_shows_progress_where_the_button_was(open_page, platform):
    from dbt_framework.shell.database import execute
    requests = f"{platform.DEMO.ops}.run_request"
    execute(platform.get_session(), f"insert into {requests} (request_id, kind, status) "
                                    "select 'busy', 'next_load', 'waiting'")
    try:
        page = open_page("simulator")
    finally:
        execute(platform.get_session(), f"delete from {requests} where request_id = 'busy'")
    assert not page.exception
    assert page.status[0].label == "Running: Deliver the next simulated load"
    assert not [button for button in page.button if button.label.startswith("Deliver load")]
