"""The gate between Bronze and Silver: is each landed batch fit to read?

A batch is read only when every earlier batch of its unit has been processed or skipped, because
history is built in order. A batch that fails a blocking check is held, and the ones behind it wait.
"""

from .model import FULL_COPY, Batch, BatchVerdict, Finding, OperatorAction, SourceTable, SourceUnit, TableDelivery

# A full copy this much smaller than the last one is more likely cut short than a mass deletion.
SMALLEST_PLAUSIBLE_COPY = 0.5


def batch_key(unit: str, batch_seq: int) -> str:
    return f"batch_held/{unit}/{batch_seq}"


def rows(count: int) -> str:
    return "1 row" if count == 1 else f"{count} rows"


def check_delivery(table: SourceTable, delivery: TableDelivery, previous: TableDelivery | None) -> tuple[Finding, ...]:
    """Everything noteworthy about one table in one batch."""
    name = delivery.table
    missing = tuple(c for c in table.columns if c not in delivery.landed_columns)
    unexpected = tuple(c for c in delivery.landed_columns if c not in table.columns)
    shrank = (
        table.load_pattern == FULL_COPY
        and previous is not None
        and delivery.landed_rows < previous.landed_rows * SMALLEST_PLAUSIBLE_COPY
    )
    findings = (
        delivery.load_status != "COMPLETE" and Finding(
            "load_incomplete", name, f"The loader marked {name} as {delivery.load_status}, not COMPLETE.", True),
        delivery.landed_rows != delivery.declared_rows and Finding(
            "row_count", name,
            f"The source sent {rows(delivery.declared_rows)} of {name} but {delivery.landed_rows} landed.", True),
        shrank and Finding(
            "copy_shrank", name,
            f"The full copy of {name} has {rows(delivery.landed_rows)}. The previous copy had "
            f"{previous.landed_rows}. Reading it would mark the missing records as deleted.", True),
        missing and Finding(
            "missing_column", name, f"{name} no longer has the column {', '.join(missing)}.", True),
        delivery.repeated_rows and Finding(
            "repeated_rows", name,
            f"{rows(delivery.repeated_rows)} of {name} had been delivered before. Silver counts each row once.", False),
        *(Finding("new_column", name, f"{name} has a new column, {column}, that Silver does not read.", False, column)
          for column in unexpected),
    )
    return tuple(finding for finding in findings if finding)


def check_batch(unit: SourceUnit, batch: Batch, previous: Batch | None) -> tuple[Finding, ...]:
    tables = {table.table: table for table in unit.tables}
    earlier = {d.table: d for d in previous.deliveries} if previous else {}
    return tuple(
        finding
        for delivery in batch.deliveries if delivery.table in tables
        for finding in check_delivery(tables[delivery.table], delivery, earlier.get(delivery.table))
    )


def judge_unit(unit: SourceUnit, batches: tuple[Batch, ...], processed: frozenset[int],
               actions: tuple[OperatorAction, ...]) -> tuple[BatchVerdict, ...]:
    """The state of every batch of one unit, oldest first."""
    decisions = {a.item_key: a for a in actions if a.action in ("accept_batch", "skip_batch")}
    verdicts: tuple[BatchVerdict, ...] = ()
    previous: Batch | None = None
    for batch in sorted(batches, key=lambda b: b.batch_seq):
        decision = decisions.get(batch_key(unit.unit, batch.batch_seq))
        verdict = _judge(unit, batch, previous, processed, decision, verdicts)
        verdicts += (verdict,)
        previous = batch if verdict.state in ("processed", "ready") else previous
    return verdicts


def _judge(unit: SourceUnit, batch: Batch, previous: Batch | None, processed: frozenset[int],
           decision: OperatorAction | None, earlier: tuple[BatchVerdict, ...]) -> BatchVerdict:
    findings = check_batch(unit, batch, previous)
    expected_seq = earlier[-1].batch_seq + 1 if earlier else batch.batch_seq
    gap = batch.batch_seq != expected_seq
    if gap:
        findings += (Finding("sequence_gap", "", f"Batch {expected_seq} has not arrived, so batch "
                                                 f"{batch.batch_seq} would be read out of order.", True),)
    state, reason = _state(batch, processed, decision, earlier, any(f.is_blocking for f in findings))
    return BatchVerdict(unit.unit, batch.batch_seq, batch.extracted_at, state, findings, reason)


def _state(batch: Batch, processed: frozenset[int], decision: OperatorAction | None,
           earlier: tuple[BatchVerdict, ...], has_blocker: bool) -> tuple[str, str]:
    if batch.batch_seq in processed:
        return "processed", decision.reason if decision else ""
    if decision and decision.action == "skip_batch":
        return "skipped", decision.reason
    blocking_batch = next((v.batch_seq for v in earlier if v.state in ("held", "waiting")), None)
    if blocking_batch is not None:
        return "waiting", f"Waits for batch {blocking_batch}."
    if decision:
        return "ready", decision.reason
    return ("held", "") if has_blocker else ("ready", "")
