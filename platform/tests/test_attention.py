from datetime import timedelta

from builders import CRM, DAY_ONE, state, verdict

from dbt_framework.core.agent_brief import brief_for
from dbt_framework.core.attention import needs_attention
from dbt_framework.core.model import BatchVerdict, Finding, NodeResult, OperatorAction, ProjectStatus, RejectedGroup

REJECTED = RejectedGroup("crm", "account", 1, 4, "90006: joined_on is not a valid date")


def keys(platform_state):
    return [item.key for item in needs_attention(platform_state)]


def failed_test(**changes):
    values = {"project": "gold_sales", "node_name": "every_category_has_a_group", "resource_type": "test",
              "attached_to": "", "status": "fail", "failures": 1, "message": "Got 1 result",
              "explanation": "Agree a group with Sales."} | changes
    return NodeResult(**values)


def test_nothing_to_report_when_all_is_well():
    assert keys(state()) == []


def test_a_unit_is_late_only_after_the_period_of_grace():
    on_the_limit = DAY_ONE + timedelta(hours=CRM.expected_every_hours + 6)
    assert keys(state(now=on_the_limit)) == []
    assert keys(state(now=on_the_limit + timedelta(minutes=1))) == ["unit_late/crm"]


def test_a_held_batch_says_how_many_wait_behind_it():
    held = BatchVerdict("crm", 2, DAY_ONE, "held", (Finding("row_count", "account", "4 sent, 3 landed.", True),))
    [item] = needs_attention(state(verdicts=(held, verdict("crm", 3, "waiting"))))
    assert item.key == "batch_held/crm/2"
    assert "1 later batch waits" in item.effect


def test_a_failed_check_brings_its_explanation():
    status = ProjectStatus("gold_sales", "failed", "RUN-0001", "", (failed_test(),))
    [item] = needs_attention(state(statuses=(status,)))
    assert "Agree a group with Sales." in item.what_happened
    assert item.actions == ("run_project",)


def test_a_project_that_could_not_start_shows_what_dbt_said():
    status = ProjectStatus("gold_sales", "failed", "RUN-0001", "Compilation Error in model x", ())
    assert "Compilation Error in model x" in needs_attention(state(statuses=(status,)))[0].what_happened


def test_a_warning_does_not_count_as_a_failure():
    status = ProjectStatus("gold_sales", "success", "RUN-0001", "", (failed_test(status="warn"),))
    assert keys(state(statuses=(status,))) == ["check_warned/gold_sales/every_category_has_a_group"]


def test_an_acknowledged_item_returns_when_something_new_happens():
    [item] = needs_attention(state(rejected=(REJECTED,)))
    acknowledged = OperatorAction(item.key, "acknowledge", "Someone", "Known.", item.evidence)
    another_row = RejectedGroup("crm", "account", 2, 5, REJECTED.example)
    assert keys(state(rejected=(REJECTED,), actions=(acknowledged,))) == []
    assert keys(state(rejected=(another_row,), actions=(acknowledged,))) == ["rejected_rows/crm/account"]


def test_the_most_urgent_item_comes_first():
    failed = ProjectStatus("gold_sales", "failed", "RUN-0001", "", (failed_test(),))
    assert keys(state(statuses=(failed,), rejected=(REJECTED,)))[0] == "project_failed/gold_sales"


def test_an_agent_is_told_not_to_decide():
    [item] = needs_attention(state(rejected=(REJECTED,)))
    assert "that decision belongs to a person" in " ".join(brief_for(item, "DEMO").split())
