from dataclasses import replace

import pytest
from builders import project, state, verdict

from dbt_framework.core.planner import can_start, failed_upstreams, gold_order, has_work, needs_run, next_silver_cycle


def test_nothing_ready_means_no_cycle():
    assert next_silver_cycle((verdict("crm", 1, "processed"), verdict("crm", 2, "held"))) is None


def test_each_unit_moves_one_batch_at_a_time():
    cycle = next_silver_cycle((
        verdict("crm", 1, "processed"),
        verdict("wms", 1, "processed"), verdict("wms", 2, "ready"), verdict("wms", 3, "ready")))
    assert cycle.batches == {"wms": 2}
    assert cycle.batch_ceiling == {"crm": 1, "wms": 2}
    assert cycle.as_of == {"crm": "2026-03-02 22:00:00", "wms": "2026-03-03 22:00:00"}


def test_a_changed_silver_is_built_again_on_what_it_has_read():
    cycle = next_silver_cycle((verdict("crm", 1, "processed"), verdict("crm", 2, "held")), is_changed=True)
    assert (cycle.batches, cycle.batch_ceiling) == ({}, {"crm": 1})
    assert next_silver_cycle((verdict("crm", 1, "held"),), is_changed=True) is None


def test_skipped_batches_are_passed_on():
    cycle = next_silver_cycle((
        verdict("crm", 1, "processed"), verdict("crm", 2, "skipped"), verdict("crm", 3, "ready")))
    assert cycle.skipped_batches == {"crm": (2,)}


def test_projects_run_after_what_they_read():
    projects = (project("gold_a", "gold_b", "gold_c"), project("gold_b", "silver"), project("gold_c", "gold_b"),
                project("silver", layer="silver"))
    assert [p.project for p in gold_order(projects)] == ["gold_b", "gold_c", "gold_a"]


def test_a_circle_is_refused():
    with pytest.raises(ValueError, match="gold_a, gold_b"):
        gold_order((project("gold_a", "gold_b"), project("gold_b", "gold_a")))


def test_a_project_is_stopped_only_by_what_it_reads():
    statuses = {"gold_sales": "failed", "gold_inventory": "success"}
    assert failed_upstreams(project("gold_trading", "gold_inventory", "gold_sales"), statuses) == ("gold_sales",)
    assert failed_upstreams(project("gold_other", "gold_inventory"), statuses) == ()


def test_gold_does_not_start_before_what_it_reads_has_ever_run():
    trading = project("gold_trading", "gold_inventory", "gold_sales")
    assert not can_start(project("gold_sales", "silver"), {})
    assert not can_start(trading, {"silver": "success", "gold_sales": "success"})
    assert can_start(trading, {"gold_inventory": "success", "gold_sales": "failed"})


@pytest.mark.parametrize(("status", "refreshed", "expected"), [
    ("success", {"silver"}, True), ("success", set(), False), ("failed", set(), True), ("blocked", set(), True),
])
def test_when_a_project_needs_to_run(status, refreshed, expected):
    assert needs_run(project("gold_sales", "silver"), {"gold_sales": status}, frozenset(refreshed)) is expected


def test_there_is_work_only_when_a_run_would_change_something():
    landed = state(verdicts=(verdict("crm", 1, "ready"),))
    assert has_work(landed)
    assert has_work(state(projects=(replace(project("silver", layer="silver"), is_changed=True),)))
    assert not has_work(state(verdicts=()))
    assert not has_work(state(verdicts=(verdict("crm", 1, "held"),)))
