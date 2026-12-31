# Decisions

Each entry says what was chosen, why, and what it costs. Challenge any of them.

## 1. A Silver run reads one batch per unit

**Why:** dbt snapshots keep one version per run. Reading three waiting batches at once would lose two
days of history, and the result would depend on when the pipeline ran.
**Cost:** Catching up takes one Silver run per waiting batch.

## 2. A held batch stops its unit, not the pipeline

**Why:** Skipping over a bad batch builds history in the wrong order. Stopping everything would let one
source hold up all the others.
**Cost:** A unit can fall behind until someone decides. The app shows how many batches wait.

## 3. Bad rows are left out one by one

**Why:** One wrong date should not hold up a day of orders. The last good version stays, so an error is
never mistaken for a deletion.
**Cost:** Silver can be incomplete for a while. It says so.

## 4. The interface is copied into each reading project

**Why:** The usual ways to share between dbt projects are cross-project `ref`, which needs a dbt Labs
account, and packages, which need network access to install. A generated source file needs neither, and a
reviewer can read it.
**Cost:** A generated file in every project. A check finds copies that are out of date.

## 5. The app writes requests, and a task does the work

**Why:** Snowflake runs `EXECUTE DBT PROJECT` from a procedure only with caller's rights, while the app
runs with its owner's rights. A task has neither problem. It also prevents overlapping runs and
leaves a record. Creating a Gold project goes the same way, so the app itself never creates a database or a
role.
**Cost:** A few seconds before a request starts.

## 6. Decisions in Python, transformations in SQL

**Why:** Whether a batch may be read, and what runs next, involves many small rules. As pure functions,
each can be tested in milliseconds. Everything that touches business data stays in dbt, where analysts can
read it.
**Cost:** Engineers need both languages.

## 7. Needs attention is worked out, not stored

**Why:** Stored alerts go stale and have to be closed by hand.
**Cost:** Showing the page takes some twenty small queries. The answer is kept for twenty seconds.

## 8. Published tables are tables, not views

**Why:** With views, readers would see bad data the moment it arrived. Because tables are built after
the checks, a failure leaves yesterday's tables in place.
**Cost:** Storage, and a rebuild in every run.

## 9. Deleted records stay in Silver, flagged

**Why:** Last year's order still needs its customer. What a deletion means differs per question, so Gold
decides.
**Cost:** Every Gold model has to consider `is_deleted`. Drafts made in the app include it.

## 10. Hand-written loads first, generated loads after that

**Why:** A story teaches, and a person can work out what should happen. Generated loads give as many
ordinary days as anyone wants. They use a hash of the load number, so each load is always the same.
**Cost:** Changing an early load means working out the later expectations again.

## 11. A second environment for the regression test

**Why:** The test empties its environment first. It must never touch data people are looking at.
**Cost:** A second set of databases. They are small.

## 12. Offline tests on fakesnow

**Why:** A reviewer can run everything within minutes without an account, and pull requests need no
Snowflake credentials.
**Cost:** It is not Snowflake. The first run in the real account found a difference that the offline
test could not show: inside a procedure, a missing value was stored as the text "None".

## 13. Permissions through managed access schemas

**Why:** The framework, not the project that builds a table, decides who reads it. It also avoids
giving the framework's owner the account-wide right to manage all grants.
**Cost:** A project owner cannot share a published table directly.

## 14. Silver tables are added by pull request, Gold projects from the app

**Why:** Every project depends on Silver, so a change there needs an engineer's review. A new Gold
project cannot harm anyone else.
**Cost:** Adding a source table takes longer than creating a Gold project.

## 15. The warehouse runtime for Streamlit

**Why:** It needs no compute pool and no network access to install packages.
**Cost:** The app is limited to the Streamlit versions Snowflake offers there. It uses 1.52.2.

## 16. One page builds both a model and its project

**Why:** An analyst has a question, not a project. Choosing the data first means the page can work out the
layer and what the project reads, and ends with a table instead of an empty shell.
**Cost:** A project cannot be created without a first table.

## 17. The app can add a table to a live project

**Why:** Being able to see the result at once matters most while a table takes shape. The page offers the
files for the repository, which stays the master copy.
**Cost:** Until the files are in the repository, the next deployment of that project removes the table's
model. In real use this belongs in a development environment.

## 18. Audit columns depend on the run, so the regression test leaves two of them out

**Why:** `step_id` and `loaded_at` differ in every run. `batch_seq` does not, so it is compared.
dbt copies the previous row when a record is deleted, audit columns included. A hook after each snapshot
corrects those rows.
**Cost:** One update statement after each snapshot.
