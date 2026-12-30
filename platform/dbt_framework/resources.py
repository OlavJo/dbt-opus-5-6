"""Files that travel inside the package. Works the same from a folder and from the zip Snowflake imports."""

from importlib.resources import files


def read_all(folder: str, suffix: str = "") -> dict[str, str]:
    """File name to content for every file in a package folder, in name order."""
    entries = sorted(files(__package__).joinpath(folder).iterdir(), key=lambda entry: entry.name)
    return {e.name: e.read_text(encoding="utf-8") for e in entries if e.is_file() and e.name.endswith(suffix)}
