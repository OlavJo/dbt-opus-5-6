"""Record what a person decided about an open item."""

from snowflake.snowpark import Session

from ..core.attention import needs_attention
from ..core.model import AttentionItem
from .database import Environment, execute
from .state import read_state


def open_items(session: Session, env: Environment) -> tuple[AttentionItem, ...]:
    return needs_attention(read_state(session, env))


def record_action(session: Session, env: Environment, item: AttentionItem, action: str, actor: str,
                  reason: str) -> None:
    """The reason is required: it is the audit trail."""
    if action not in item.actions:
        raise ValueError(f"{action} is not possible for {item.key}")
    if not reason.strip():
        raise ValueError("Give a reason. It is kept as the record of this decision.")
    execute(session, f"insert into {env.ops}.operator_action (item_key, action, actor, reason, evidence, acted_at) "
                     "select ?, ?, ?, ?, ?, current_timestamp()::timestamp_ntz",
            item.key, action, actor, reason.strip(), item.evidence)
