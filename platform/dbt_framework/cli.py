"""Command line for engineers and CI. Run 'python -m dbt_framework.cli --help' from platform/."""

import argparse
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from snowflake.snowpark import Session

from .shell.database import Environment
from .shell.deploy import deploy_everything
from .shell.offline import connect, emulator, offline_dbt, prepare
from .shell.projects import compile_project, layer_problems, project_folders, release_problems, sync
from .shell.regression import Check, run_regression, write_expected_files
from .shell.worker import submit, wake_task


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    return options.run(options)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="framework", description="dbt framework")
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("sync", help="copy interfaces and shared macros into every project")
    command.add_argument("--check", action="store_true", help="only report files that are out of date")
    command.set_defaults(run=_sync)

    command = commands.add_parser("check", help="check the layering rules and breaking interface changes")
    command.add_argument("--released", type=Path, help="repos/ folder of the released version, to compare with")
    command.set_defaults(run=_check)

    command = commands.add_parser("regression", help="run the regression test on this machine, without Snowflake")
    command.add_argument("--accept", action="store_true", help="save the published tables as the expected ones")
    command.set_defaults(run=_regression)

    command = commands.add_parser("demo", help="open the UI on this machine, without Snowflake")
    command.set_defaults(run=_demo)

    command = commands.add_parser("deploy", help="deploy an environment to Snowflake")
    command.add_argument("environment", choices=["DEMO", "CI"])
    command.set_defaults(run=_deploy)

    command = commands.add_parser("start-regression", help="start the regression test in Snowflake")
    command.set_defaults(run=_start_regression)
    return parser


def _sync(options: argparse.Namespace) -> int:
    changed = sync(check_only=options.check)
    _report(f"{'Out of date' if options.check else 'Updated'}: {name}" for name in changed)
    return 1 if options.check and changed else 0


def _check(options: argparse.Namespace) -> int:
    projects = [compile_project(folder) for folder in project_folders()]
    problems = layer_problems(projects)
    if options.released:
        problems += release_problems(projects, options.released)
    _report(problems or ["Every project keeps to its layer and its published interface."])
    return 1 if problems else 0


def _regression(options: argparse.Namespace) -> int:
    env = Environment("CI")
    with emulator() as port, tempfile.TemporaryDirectory() as folder:
        session = connect(port)
        prepare(session, env)
        dbt = offline_dbt(env, port, Path(folder))
        if options.accept:
            checks = run_regression(session, env, dbt, extra_loads=0)
            write_expected_files(session, env)
        else:
            checks = run_regression(session, env, dbt)
    return _report_checks(checks)


def _demo(_: argparse.Namespace) -> int:
    from streamlit.web import cli as streamlit_cli  # Only this command needs Streamlit.
    os.environ["FRAMEWORK_OFFLINE"] = "1"
    sys.argv = ["streamlit", "run", str(Path(__file__).parents[1] / "ui" / "streamlit_app.py")]
    return streamlit_cli.main()


def _deploy(options: argparse.Namespace) -> int:
    deploy_everything(_snowflake(), Environment(options.environment), with_ui=options.environment == "DEMO")
    _report([f"{options.environment} is deployed."])
    return 0


def _start_regression(_: argparse.Namespace) -> int:
    request = submit(_snowflake(), Environment("CI"), wake_task, "run_regression", "Command line")
    _report([f"Request {request} is waiting for the worker. Follow it on the Simulator page."])
    return 0


def _snowflake() -> Session:
    """Connect with a programmatic access token taken from the environment, never from a file."""
    return Session.builder.configs({
        "account": os.environ["SNOWFLAKE_ACCOUNT"], "user": os.environ["SNOWFLAKE_USER"],
        "role": os.environ["SNOWFLAKE_ROLE"], "authenticator": "PROGRAMMATIC_ACCESS_TOKEN",
        "token": os.environ["SNOWFLAKE_TOKEN"],
    }).create()


def _report_checks(checks: tuple[Check, ...]) -> int:
    failed = [check for check in checks if not check.passed]
    _report(f"FAILED  load {c.load_number}, {c.name}\n  expected: {c.expected}\n  actual:   {c.actual}" for c in failed)
    _report([f"{len(checks) - len(failed)} of {len(checks)} checks passed."])
    return 1 if failed else 0


def _report(lines: Sequence[str]) -> None:
    for line in lines:
        print(line)


if __name__ == "__main__":
    sys.exit(main())
