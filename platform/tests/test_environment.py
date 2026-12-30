"""The app's package list is read only by Snowflake, so no offline run would notice a mistake in it."""

import re
from pathlib import Path

import yaml

ENVIRONMENT = Path(__file__).parents[1] / "ui" / "environment.yml"


def test_snowflake_accepts_the_way_the_versions_are_written():
    dependencies = yaml.safe_load(ENVIRONMENT.read_text(encoding="utf-8"))["dependencies"]
    versions = dict(re.fullmatch(r"([a-z-]+)=?(.*)", item).groups() for item in dependencies)
    # Snowflake reads python=3.11 as exactly 3.11, which does not exist, and then refuses to open the app.
    assert versions["python"] == "3.11.*"
    # Streamlit in Snowflake falls back to an older version when none is given.
    assert re.fullmatch(r"\d+\.\d+\.\d+", versions["streamlit"])
