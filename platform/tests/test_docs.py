"""The code map stays true: it names every file, and every function in its diagrams exists."""

import re
from pathlib import Path

PLATFORM = Path(__file__).parents[1]
CODE_MAP = (PLATFORM.parent / "docs" / "code-map.md").read_text(encoding="utf-8")
SOURCES = [path for folder in ("dbt_framework", "ui") for path in (PLATFORM / folder).rglob("*.py")]


def test_every_file_is_on_the_map():
    names = {path.name for path in SOURCES if path.name != "__init__.py" and path.parent.name != "views"}
    assert {name for name in names if f"`{name}`" not in CODE_MAP} == set()


def test_every_function_in_a_diagram_exists():
    drawn = set(re.findall(r'"(\w+)<br/>(\w+\.py)"', CODE_MAP))
    assert len(drawn) > 40
    real = {(name, path.name) for path in SOURCES
            for name in re.findall(r"^def (\w+)", path.read_text(encoding="utf-8"), re.MULTILINE)}
    assert drawn - real == set()
