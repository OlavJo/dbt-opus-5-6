import pytest
from builders import CRM, batch, delivery

from dbt_framework.core.gate import judge_unit
from dbt_framework.core.model import OperatorAction

NOTHING = frozenset()


def states(*batches, processed=NOTHING, actions=()):
    return [v.state for v in judge_unit(CRM, batches, processed, actions)]


def decide(action, seq):
    return OperatorAction(f"batch_held/crm/{seq}", action, "Someone", "A reason")


def test_a_clean_batch_is_ready():
    assert states(batch(1)) == ["ready"]


@pytest.mark.parametrize(("problem", "code"), [
    (delivery(rows=10, landed_rows=9), "row_count"),
    (delivery(load_status="LOADING"), "load_incomplete"),
    (delivery(landed_columns=("account_no",)), "missing_column"),
    (delivery(rows=4), "copy_shrank"),
])
def test_a_damaging_batch_is_held(problem, code):
    verdicts = judge_unit(CRM, (batch(1), batch(2, problem)), frozenset({1}), ())
    assert verdicts[-1].state == "held"
    assert [f.code for f in verdicts[-1].findings] == [code]


@pytest.mark.parametrize(("oddity", "code"), [
    (delivery(repeated_rows=3), "repeated_rows"),
    (delivery(landed_columns=("account_no", "email", "referral_code")), "new_column"),
])
def test_an_odd_batch_is_reported_but_not_held(oddity, code):
    [verdict] = judge_unit(CRM, (batch(1, oddity),), NOTHING, ())
    assert verdict.state == "ready"
    assert [f.code for f in verdict.findings] == [code]


def test_a_copy_of_exactly_half_the_size_is_plausible():
    assert states(batch(1), batch(2, delivery(rows=5)), processed=frozenset({1})) == ["processed", "ready"]


def test_later_batches_wait_behind_a_held_one():
    assert states(batch(1, delivery(landed_rows=9)), batch(2), batch(3)) == ["held", "waiting", "waiting"]


def test_a_missing_batch_number_holds_the_next_one():
    assert states(batch(1), batch(3), processed=frozenset({1})) == ["processed", "held"]


def test_skipping_lets_the_next_batch_through():
    broken = batch(2, delivery(rows=1))
    assert states(batch(1), broken, batch(3), processed=frozenset({1}),
                  actions=(decide("skip_batch", 2),)) == ["processed", "skipped", "ready"]


def test_a_skipped_copy_is_not_the_yardstick_for_the_next_one():
    """Batch 3 is compared with batch 1. Against the skipped batch 2 it would look fine."""
    assert states(batch(1), batch(2, delivery(rows=1)), batch(3, delivery(rows=2)), processed=frozenset({1}),
                  actions=(decide("skip_batch", 2),)) == ["processed", "skipped", "held"]


def test_accepting_overrides_the_checks():
    assert states(batch(1), batch(2, delivery(rows=1)), processed=frozenset({1}),
                  actions=(decide("accept_batch", 2),)) == ["processed", "ready"]
