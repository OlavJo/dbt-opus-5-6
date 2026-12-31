"""What to run next. Pure: the caller runs the plan and comes back with the result."""

from datetime import datetime

from .model import BatchVerdict, PlatformState, Project, SilverCycle

SILVER = "silver"


def next_silver_cycle(verdicts: tuple[BatchVerdict, ...], is_changed: bool = False) -> SilverCycle | None:
    """The next Silver run, or None when no batch is ready and Silver itself has not changed.

    A changed Silver project is built again on the batches it has already read.

    Each unit moves by at most one batch. A unit that is three batches behind takes three cycles,
    so its history gets one version per batch, exactly as if it had never fallen behind.
    """
    units = sorted({v.unit for v in verdicts})
    batches = {unit: batch.batch_seq for unit in units if (batch := _first(verdicts, unit, "ready"))}
    has_read_before = any(v.state == "processed" for v in verdicts)
    if not batches and not (is_changed and has_read_before):
        return None
    ceiling = {unit: batches.get(unit, _last_processed_seq(verdicts, unit)) for unit in units}
    extracted = {(v.unit, v.batch_seq): v.extracted_at for v in verdicts}
    return SilverCycle(
        batches=batches,
        batch_ceiling=ceiling,
        skipped_batches={
            unit: skipped for unit in units
            if (skipped := tuple(v.batch_seq for v in verdicts if v.unit == unit and v.state == "skipped"))
        },
        as_of={unit: _text(extracted[unit, seq]) for unit, seq in ceiling.items() if (unit, seq) in extracted},
    )


def gold_order(projects: tuple[Project, ...]) -> tuple[Project, ...]:
    """Enabled Gold projects, each after everything it reads from."""
    remaining = [p for p in projects if p.layer != SILVER and p.is_enabled]
    names = {p.project for p in remaining}
    ordered: tuple[Project, ...] = ()
    while remaining:
        done = {p.project for p in ordered}
        ready = sorted((p for p in remaining if not (set(p.reads_from) & names) - done), key=lambda p: p.project)
        if not ready:
            raise ValueError("These projects read from each other in a circle: "
                             + ", ".join(sorted(p.project for p in remaining)))
        ordered += tuple(ready)
        remaining = [p for p in remaining if p not in ready]
    return ordered


def has_work(state: PlatformState) -> bool:
    """Would a run do anything now? A held batch alone gives it nothing to do."""
    statuses = {s.project: s.status for s in state.statuses}
    silver_changed = any(p.is_changed for p in state.projects if p.layer == SILVER)
    return next_silver_cycle(state.verdicts, silver_changed) is not None or any(
        can_start(p, statuses) and needs_run(p, statuses, frozenset()) for p in gold_order(state.projects))


def failed_upstreams(project: Project, statuses: dict[str, str]) -> tuple[str, ...]:
    """Projects this one reads from whose latest run did not succeed."""
    return tuple(name for name in project.reads_from if statuses.get(name, "success") != "success")


def can_start(project: Project, statuses: dict[str, str]) -> bool:
    """False while something it reads has never run: there are no tables to read yet, and nothing is wrong."""
    return all(name in statuses for name in project.reads_from)


def needs_run(project: Project, statuses: dict[str, str], refreshed: frozenset[str]) -> bool:
    """A Gold project runs when what it reads was refreshed, it was deployed again, or its last run did not succeed."""
    return bool(set(project.reads_from) & refreshed) or project.is_changed or statuses.get(project.project) != "success"


def _first(verdicts: tuple[BatchVerdict, ...], unit: str, state: str) -> BatchVerdict | None:
    return next((v for v in verdicts if v.unit == unit and v.state == state), None)


def _last_processed_seq(verdicts: tuple[BatchVerdict, ...], unit: str) -> int:
    return max((v.batch_seq for v in verdicts if v.unit == unit and v.state == "processed"), default=0)


def _text(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M:%S")
