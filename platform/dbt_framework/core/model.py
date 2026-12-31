"""The values the framework reasons about. Every type here is immutable."""

from dataclasses import dataclass
from datetime import datetime

CHANGE_RECORDS = "change_records"
FULL_COPY = "full_copy"
APPEND_ONLY = "append_only"

# The kinds of Gold project.
GOLD = "gold"                  # one business domain, reads Silver only
CROSS_DOMAIN = "cross_domain"  # combines domains


# ---- What is registered ----------------------------------------------------------------------

@dataclass(frozen=True)
class SourceTable:
    unit: str
    table: str
    load_pattern: str
    key: tuple[str, ...]
    columns: tuple[str, ...]


@dataclass(frozen=True)
class SourceUnit:
    """A group of related tables that one source system delivers together."""
    unit: str
    title: str
    owner: str
    database: str
    schema: str
    expected_every_hours: int
    tables: tuple[SourceTable, ...] = ()


@dataclass(frozen=True)
class Project:
    project: str
    layer: str  # silver, gold or cross_domain
    title: str
    owner: str
    purpose: str
    reads_from: tuple[str, ...]
    is_enabled: bool = True
    is_changed: bool = False  # deployed after its latest run started, so its tables are out of date


# ---- What has landed -------------------------------------------------------------------------

@dataclass(frozen=True)
class TableDelivery:
    """One table within one batch: what the loader declared, and what is really there."""
    table: str
    load_status: str  # LOADING, COMPLETE or FAILED, as written by the loader
    declared_rows: int
    landed_rows: int
    repeated_rows: int = 0
    landed_columns: tuple[str, ...] = ()


@dataclass(frozen=True)
class Batch:
    unit: str
    batch_seq: int
    extracted_at: datetime
    deliveries: tuple[TableDelivery, ...]


# ---- What the gate concluded -----------------------------------------------------------------

@dataclass(frozen=True)
class Finding:
    """One observation about a batch. A blocking finding holds it, the others are only reported."""
    code: str
    table: str
    message: str
    is_blocking: bool
    column: str = ""


@dataclass(frozen=True)
class BatchVerdict:
    unit: str
    batch_seq: int
    extracted_at: datetime
    state: str  # processed, ready, held, waiting or skipped
    findings: tuple[Finding, ...] = ()
    reason: str = ""


# ---- What an operator decided ----------------------------------------------------------------

@dataclass(frozen=True)
class OperatorAction:
    item_key: str
    action: str  # accept_batch, skip_batch or acknowledge
    actor: str
    reason: str
    # What the item looked like when it was acknowledged. A new occurrence looks different and reopens it.
    evidence: str = ""


# ---- What ran --------------------------------------------------------------------------------

@dataclass(frozen=True)
class SilverCycle:
    """One Silver run. It moves each unit forward by at most one batch, or by none when only the code changed."""
    batches: dict[str, int]
    batch_ceiling: dict[str, int]
    skipped_batches: dict[str, tuple[int, ...]]
    as_of: dict[str, str]


@dataclass(frozen=True)
class NodeResult:
    project: str
    node_name: str
    resource_type: str
    attached_to: str
    status: str
    failures: int
    message: str
    explanation: str
    failing_rows_sql: str = ""


@dataclass(frozen=True)
class ProjectStatus:
    """The most recent framework run of one project."""
    project: str
    status: str  # success, failed or blocked
    run_id: str
    message: str
    results: tuple[NodeResult, ...] = ()


@dataclass(frozen=True)
class RejectedGroup:
    """Rows of one table that Silver left out and the source has not corrected."""
    unit: str
    table: str
    row_count: int
    latest_batch_seq: int
    example: str


# ---- What a person needs to know -------------------------------------------------------------

@dataclass(frozen=True)
class AttentionItem:
    key: str
    severity: str  # act, check or note
    title: str
    what_happened: str
    effect: str
    what_to_do: str
    runbook: str
    owner: str
    actions: tuple[str, ...] = ()
    details: tuple[str, ...] = ()
    failing_rows_sql: str = ""
    evidence: str = ""


@dataclass(frozen=True)
class PlatformState:
    """Everything needed to say what needs attention. Read once by the shell, then never changed."""
    now: datetime
    units: tuple[SourceUnit, ...]
    projects: tuple[Project, ...]
    verdicts: tuple[BatchVerdict, ...]
    statuses: tuple[ProjectStatus, ...] = ()
    rejected: tuple[RejectedGroup, ...] = ()
    actions: tuple[OperatorAction, ...] = ()
    unfinished_run: str = ""
