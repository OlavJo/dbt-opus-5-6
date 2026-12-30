from dbt_framework.shell.database import insert, run_script


class RecordingSession:
    """Stands in for a Snowpark session and remembers what it was asked to run."""

    def __init__(self):
        self.calls = []

    def sql(self, statement, params=None):
        self.calls.append((statement, params))
        return self

    def collect(self):
        return []


def test_missing_values_are_written_as_null_and_not_bound():
    """Inside a Snowflake procedure a bound None would arrive as the text 'None'."""
    session = RecordingSession()
    insert(session, "t", [{"a": 1, "b": None}, {"a": None, "b": "x"}])
    assert session.calls == [("insert into t (a, b) values (?, null), (null, ?)", [1, "x"])]


def test_a_script_runs_one_statement_at_a_time():
    session = RecordingSession()
    run_script(session, "-- A comment;\nselect '{{name}}';\n\nselect 2;\n", name="x")
    assert [statement for statement, _ in session.calls] == ["select 'x'", "select 2"]
