"""Hand an open item to a coding agent, with everything it needs and the limits it must respect."""

from .model import AttentionItem


def brief_for(item: AttentionItem, environment: str) -> str:
    details = "\n".join(f"- {line}" for line in item.details) or "- No further details were recorded."
    query = f"\nQuery that returns the failing rows:\n\n```sql\n{item.failing_rows_sql.strip()}\n```\n" \
        if item.failing_rows_sql else ""
    return f"""Investigate this open item in the dbt framework, environment {environment}.

Item: {item.key}
What happened: {item.what_happened}
Effect: {item.effect}
Suggested next step: {item.what_to_do}
Owner: {item.owner}

Details:
{details}
{query}
Follow docs/runbooks/{item.runbook}.md. Find the cause and show the rows that prove it.
Propose a fix as a pull request with the regression test passing. Do not accept, skip or
acknowledge the item yourself: that decision belongs to a person.
"""
