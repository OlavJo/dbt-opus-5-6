"""Open every page on the offline platform. Slow (a few minutes), so it runs with 'pytest -m ui'."""

import os

import pytest

pytestmark = pytest.mark.ui
PAGES = ("home", "attention", "loads", "runs", "catalogue", "follow", "draft_model", "new_project", "new_source",
         "guide", "simulator", "regression")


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


def test_the_project_form_shows_the_files_once_it_is_complete(open_page):
    page = open_page("new_project")
    for box, value in zip(page.text_input, ("gold_care", "Customer care", "Care team", "Who needs help?", "care"),
                          strict=True):
        box.set_value(value)
    page.run()
    assert not page.exception
    assert "source('silver', 'customer')" in page.code[0].value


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
