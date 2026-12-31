# High-level design

## What it is for

Source systems copy their data into Snowflake in batches. This framework turns those copies into data
that analysts can trust, and lets a small team run it from one app. It uses open source dbt 1.12.3 in
Snowflake, and nothing from a dbt Labs account.

Three promises shape the design:

1. **Bad data is stopped or set aside, and someone is told in plain words.**
2. **History is complete and repeatable.** The same batches always give the same Silver, whenever they are read.
3. **An analyst writes business logic and little else.**

## The parts

```mermaid
flowchart LR
  subgraph Landing databases
    shop[shop<br/>change records]
    crm[crm<br/>full copies]
    wms[wms<br/>copies and new rows]
  end
  shop & crm & wms --> gate{Gate}
  gate -->|accepted batches| silver[Silver project]
  silver -->|published interface| sales[gold_sales] & inventory[gold_inventory]
  sales & inventory -->|published interface| trading[gold_trading]
  app[Streamlit app] -->|request| worker[Worker task]
  worker --> gate
  worker -.->|what happened| control[(Control database)]
  control -.-> app
```

| Part | What it does | Where |
|---|---|---|
| Gate | Decides whether a landed batch is fit to read | `platform/dbt_framework/core/gate.py` |
| Silver project | Types, checks, entities, history, cross references | `repos/silver` |
| Gold projects | Business rules, one project per data mart | `repos/gold_*` |
| Worker | A Snowflake task that runs the pipeline, one request at a time | `platform/dbt_framework/shell/` |
| Control database | What is registered, what ran, what people decided | `platform/dbt_framework/sql/control_tables.sql` |
| App | The only thing most people see | `platform/ui` |
| Simulator | Plays the source systems, and is the regression test | `platform/dbt_framework/simulation` |

## One environment

An environment is a complete copy of the platform. The names of its databases start with the
environment, so environments never share anything.

| Database | Contents |
|---|---|
| `DEMO_LANDING_SHOP`, `DEMO_LEGACY_CRM`, `DEMO_LANDING_WMS` | Bronze. Each loading team has its own layout. |
| `DEMO_SILVER` | `STAGING`, `ENTITIES`, `HISTORY`, `QUALITY`, and `PUBLISHED` |
| `DEMO_GOLD_SALES` and one for each other Gold project | `WORK` and `PUBLISHED` |
| `DEMO_SANDBOX` | Where a developer tries a change |
| `DEMO_CONTROL` | `REGISTRY`, `OPS`, and `APP` with the app, the worker and the dbt project objects |

`CI` is a second environment that only the regression test uses.

## From landing to Gold

### What the framework expects from a loader

The framework does not load data. It expects two things from whoever does:

- **A control table**, `LOAD_CONTROL.BATCH`, in the landing database. It has one row per table and batch:
  the batch number, when it was extracted, the status, and how many rows the source sent. A loader with
  a different control table can offer this one as a view.
- **Audit columns** on every row: `_batch_seq`, `_row_no` and `_extracted_at`. Change records also have
  `_op`, `_source_seq` and `_changed_at`.

Business columns are read as text, so a value that does not convert can be reported instead of failing
the load.

### The gate

| Check | Result |
|---|---|
| The loader has not marked the table COMPLETE | Held |
| The number of rows differs from what the source sent | Held |
| A full copy has less than half the rows of the previous one | Held |
| A column that Silver reads is gone | Held |
| A batch number is missing | Held |
| A new column has appeared | Reported |
| Rows were delivered before | Reported, and counted once |

When a batch is held, later batches of the same unit wait, because history has to be built in order. A
person can wait for a resend, accept the batch, or skip it. Every decision needs a reason and is kept.

### Silver, in four steps

| Step | Rule | Example |
|---|---|---|
| `staging` | One Bronze table. Typed and checked. No rows are removed. | `stg_shop__order_line` |
| `entities` | Tables of one unit, brought together. One current row per key. | `shop_customer` joins the address |
| `snapshots` | dbt snapshots keep every version (SCD2). | `shop_customer_snapshot` |
| `published` | What others may read, with a contract. | `customer`, `customer_history` |

The three ways of loading differ only in `staging` and `entities`. From there on, a customer that was
deleted by a delete record and a loyalty member that is missing from a full copy look the same.

Cross references (`xref_customer`, `xref_product`) are the only models that join Silver tables.

**What Silver guarantees to Gold:** a key is never repeated in a current table and never disappears.
Deleted records are flagged. The versions of a record follow each other without gaps. The columns are
those in the interface, with those types. Rows that could not be accepted are in `QUALITY.REJECTED_ROWS`,
each with a reason.

**Where a row came from.** Every published Silver table except the cross references ends with three audit
columns: `batch_seq`, the Bronze batch that brought this version, `step_id`, the run step that stored it, and
`loaded_at`, when that happened. With `batch_seq` a person can go back to the landed rows, and with `step_id`
to the run and its log.

### How history stays repeatable

- Each Silver run reads at most one new batch per unit. If three batches are waiting, Silver runs three
  times. Catching up after a week gives the same versions as running every day.
- A version starts when the source says the record changed. A deletion that is only visible as a missing
  row is dated with the extract time of the batch. The time at which the pipeline happened to run is
  never used.

One limit follows from using dbt snapshots: **there is one version per batch**. If a record changes twice
within a batch, Silver keeps the last state. The change in between is still in Bronze.

### Gold

A Gold project is an ordinary dbt project. Three folders matter:

- `models/published/` is what others may read.
- `models/intermediate/` holds steps on the way. Checks belong here. When one fails, dbt does not build
  what comes after it, so readers keep yesterday's good table and never see a bad one.
- `framework/` is written by the framework: the tables the project may read, as dbt sources, and a few
  shared macros.

`framework.yml` says what the project is and what it reads. Domain projects read only Silver.
Cross-domain projects may read other Gold projects as well.

**Build a model** in the app writes such a project, or adds a table to one, from choices on a page: the main
table, related tables, columns and calculations. What it writes are the same files a person would write, so
the work can continue in an editor. It offers only joins that cannot repeat a row, and refuses a change that
would take a column away from another project.

The registry also keeps the SQL and description files of every model. The **Catalogue** shows them with the
latest checks, so nobody needs the repository to see how a number is made.

## The interface between projects

The published models of a project, with their keys, columns, types and descriptions, are its interface.
When a project changes, `framework sync` copies its interface into every project that reads it.

- An analyst has all available tables and descriptions in the editor, with no access to Silver's code.
- A pull request shows exactly what readers will see change.
- Removing or retyping something is refused unless the first number of the version goes up.
- Each repository stays complete. No project needs another one's code to compile.

The rules are enforced twice: by a check on the pull request, and by permissions. Each project has its
own role, which can read only the `PUBLISHED` schemas of the projects it lists.

## Running it

```mermaid
sequenceDiagram
  actor Person
  Person->>App: Run the pipeline
  App->>Control database: write a request
  App->>Worker task: wake up
  loop while a batch is ready
    Worker task->>Silver: dbt build, one batch per unit
  end
  Worker task->>Gold: dbt build, each project after what it reads
  Gold-->>Control database: result of every model and check
  App->>Control database: read state, work out what needs attention
```

- The app never runs dbt itself. Closing the browser does not stop a run, and two runs cannot overlap.
- A failed Gold project stops only the projects that read it. It is retried in the next run.
- A project that was deployed again counts as out of date. The next run builds it on the data it has already
  read, and then everything that reads from it.
- A Gold project does not start until everything it reads has run at least once. Before the first load, a run
  does nothing. The app switches the button off when no run would change anything.
- A batch counts as read only after Silver has succeeded, so an interrupted run can simply be repeated.
- The worker also has a daily schedule, which is switched off until someone turns it on.

**Needs attention** is not a table. It is worked out from the current state each time it is shown.
An item disappears when its cause is gone, and nobody has to close tickets. An acknowledged item comes
back if something new happens.

## How the code is organised

The Python follows *functional core, imperative shell*:

- `core/` makes every decision, using plain immutable values. It has no access to Snowflake, files or a clock.
- `shell/` reads state, asks `core/` what to do, does it, and writes down the result.

The same code runs in the worker, in the app, on a laptop and in CI. Only two things differ on a laptop:
dbt is started as a program instead of with `EXECUTE DBT PROJECT`, and fakesnow stands in for Snowflake.

## How it is tested

| Test | What it covers | Where it runs |
|---|---|---|
| Unit tests | Every decision in `core/`, and that generated projects compile | Laptop, CI |
| Layer and interface checks | The rules above, on the real projects | Laptop, CI |
| Regression test | Nine scripted loads and two generated ones, through every layer | Laptop, CI, Snowflake |
| UI tests | Every page opens. A decision can be recorded | Laptop, CI |

Expected results are written by hand beside each load. After the last scripted load, every published
row is compared with a file that is reviewed in pull requests.

The offline stand-in has no roles, tasks, dbt project objects or Streamlit runtime, and it differs from
Snowflake in details. The regression test in Snowflake is therefore the one that counts for a release.

## From prototype to real use

| In this prototype | In real use |
|---|---|
| One repository with folders | One repository per folder under `repos/`, each with its own owners. `framework sync` then opens pull requests in the reading repositories. |
| A project or table saved in the app is live at once, and the next deployment removes tables the repository lacks | The same, but in a development environment. Production is deployed only from the repository. |
| Problems are shown in the app | Also sent by e-mail or chat, using a Snowflake notification integration |
| Anyone who can open the app can decide | Separate roles for looking, deciding and creating |
| Full copies are all kept in Bronze | Agree how long to keep them. History cannot be rebuilt from copies that are gone. |
| Published tables are rebuilt in full | Large tables become incremental, as `stock_movement` already is |
