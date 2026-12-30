# Extend the simulation

Every new framework feature should get a load that shows it. The same load then tests it for good.

1. Copy the last file in `platform/dbt_framework/simulation/loads/` to the next number.
2. Write the story, what to look at, and the rows. Keep it small enough to read on one screen.
   - `same as previous load` repeats a full copy.
   - `declared_rows` lets the source claim a different number of rows than it sends.
   - `unit:` lets one load contain two batches from the same unit.
   - `operator:` makes a decision on an open item before the load arrives.
3. Work out the expected result **by hand** and write it under `expect:`. Do not copy it from a run,
   or the test proves nothing.
4. Run `python -m dbt_framework.cli regression`. When the only differences are in the expected files,
   run it again with `--accept` and review the difference before you commit it.

Generated loads start after the last scripted one, so their numbers move up when you add a load.
To simulate a new source system, add it to `simulation/units.py`.
