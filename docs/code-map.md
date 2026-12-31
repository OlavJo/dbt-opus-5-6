# Code map

What each Python file under `platform/` does, and which functions take part in each process. For the reasons
behind it, read [the design](hld.md). To review the code file by file, follow [the reading order](reading-order.md).

## The idea in one picture

The code is split by one question: does it decide something, or does it touch something?

```mermaid
flowchart LR
  ui["ui/<br/>pages people see"]:::ui --> shell
  cli["cli.py<br/>commands for engineers and CI"]:::ui --> shell
  ui --> core
  ui --> simulation
  shell["shell/<br/>reads, writes and starts dbt"]:::shell --> core["core/<br/>makes every decision"]:::core
  shell --> simulation["simulation/<br/>what the source systems send"]:::core
  shell --> outside[("Snowflake, files, dbt")]:::outside
  classDef ui fill:#E9DDF5,stroke:#7A5BA6,color:#1D2327
  classDef shell fill:#D6E4F5,stroke:#4A78A8,color:#1D2327
  classDef core fill:#CDE8DC,stroke:#3F8A6B,color:#1D2327
  classDef outside fill:#E6E8EB,stroke:#8A9299,color:#1D2327
```

- **Green** is pure: values in, values out. It never sees Snowflake, a file or the clock, so a test needs neither.
- **Blue** does the work. It reads the current state, asks green what to do, does it and writes down the result.
- **Purple** is where a person starts something.
- **Grey** is outside the Python code.

The colours mean the same in every diagram below. An arrow means "calls" or "leads to".

## A button in the app

The app never runs dbt. It writes a request, and a Snowflake task carries it out.

```mermaid
flowchart LR
  button["request<br/>common.py"]:::ui --> submit["submit<br/>worker.py"]:::shell
  submit --> table[("OPS.RUN_REQUEST")]:::outside
  submit --> wake["wake_task<br/>worker.py"]:::shell
  wake --> task[["WORKER task"]]:::outside --> entry["run_in_snowflake<br/>worker.py"]:::shell
  entry --> loop["work_through_requests<br/>worker.py"]:::shell
  table --> loop
  loop --> handle["_handle<br/>worker.py"]:::shell
  handle --> run["run_pipeline<br/>pipeline.py"]:::shell
  handle --> load["deliver_next_load<br/>simulator.py"]:::shell
  handle --> create["create_project<br/>onboarding.py"]:::shell
  handle --> save["save_model<br/>onboarding.py"]:::shell
  handle --> reset["reset<br/>simulator.py"]:::shell
  handle --> regression["run_regression<br/>regression.py"]:::shell
  classDef ui fill:#E9DDF5,stroke:#7A5BA6,color:#1D2327
  classDef shell fill:#D6E4F5,stroke:#4A78A8,color:#1D2327
  classDef outside fill:#E6E8EB,stroke:#8A9299,color:#1D2327
```

After a load, a new project or a saved table, `_handle` also calls `run_pipeline`. When the task wakes on its
schedule and no request is waiting, `run_in_snowflake` runs the pipeline.

## Running the pipeline

First Silver, once for each outstanding round of batches. Then the Gold projects that need it, in order.

```mermaid
flowchart TB
  run["run_pipeline<br/>pipeline.py"]:::shell --> silver["_run_silver<br/>pipeline.py"]:::shell
  run --> gold["_run_gold<br/>pipeline.py"]:::shell

  subgraph again ["Again, while a batch is ready"]
    verdicts["read_verdicts<br/>state.py"]:::shell --> judge["judge_unit<br/>gate.py"]:::core
    judge -->|"held or ready"| cycle["next_silver_cycle<br/>planner.py"]:::core
  end
  silver --> verdicts
  cycle -->|"one batch per unit"| dbt

  subgraph each ["For each Gold project"]
    order["gold_order<br/>planner.py"]:::core --> needs["needs_run<br/>planner.py"]:::core
    needs --> start["can_start<br/>planner.py"]:::core
    start --> upstream["failed_upstreams<br/>planner.py"]:::core
  end
  gold --> order
  upstream --> dbt["dbt_in_snowflake<br/>dbt_runner.py"]:::shell
  dbt --> project[["dbt build"]]:::outside --> results[("OPS tables")]:::outside
  classDef shell fill:#D6E4F5,stroke:#4A78A8,color:#1D2327
  classDef core fill:#CDE8DC,stroke:#3F8A6B,color:#1D2327
  classDef outside fill:#E6E8EB,stroke:#8A9299,color:#1D2327
```

On a laptop, `dbt_on_this_machine` takes the place of `dbt_in_snowflake`. Nothing else changes.

## What needs attention

Open items are worked out each time from the current state. They are not stored.

```mermaid
flowchart LR
  tables[("Bronze, REGISTRY, OPS")]:::outside --> read["read_state<br/>state.py"]:::shell
  read -->|"PlatformState"| attention["needs_attention<br/>attention.py"]:::core
  attention -->|"items"| page["open_items<br/>common.py"]:::ui
  page --> brief["brief_for<br/>agent_brief.py"]:::core
  page -->|"a person decides"| record["record_action<br/>decisions.py"]:::shell
  record --> actions[("OPS.OPERATOR_ACTION")]:::outside
  actions -.->|"read next time"| read
  classDef ui fill:#E9DDF5,stroke:#7A5BA6,color:#1D2327
  classDef shell fill:#D6E4F5,stroke:#4A78A8,color:#1D2327
  classDef core fill:#CDE8DC,stroke:#3F8A6B,color:#1D2327
  classDef outside fill:#E6E8EB,stroke:#8A9299,color:#1D2327
```

## Building a model in the app

The page turns choices into SQL and files. The request goes through the worker, as shown above, which checks
everything again before it saves.

```mermaid
flowchart TB
  subgraph page ["On the page: build_model.py"]
    offered["columns_offered<br/>model_draft.py"]:::core --> problems["problems_with_draft<br/>model_draft.py"]:::core
    problems --> sql["draft_query<br/>model_draft.py"]:::core
    sql --> preview["runnable<br/>model_draft.py"]:::core
    sql --> describe["describe_draft<br/>model_draft.py"]:::core
    describe --> write["write_model<br/>gold_scaffold.py"]:::core
  end
  write --> request["request<br/>common.py"]:::ui
  request -->|"new project"| create["create_project<br/>onboarding.py"]:::shell
  request -->|"existing project"| save["save_model<br/>onboarding.py"]:::shell

  create --> check1["problems_with<br/>gold_scaffold.py"]:::core
  check1 --> generate["generate_project<br/>gold_scaffold.py"]:::core
  generate --> publish["publish_files<br/>deploy.py"]:::shell
  publish --> register1["register_project<br/>registration.py"]:::shell

  save --> check2["problems_with_model<br/>gold_scaffold.py"]:::core
  check2 --> add["add_files<br/>deploy.py"]:::shell
  add --> register2["register_model<br/>registration.py"]:::shell

  register1 & register2 --> run["run_pipeline<br/>pipeline.py"]:::shell
  classDef ui fill:#E9DDF5,stroke:#7A5BA6,color:#1D2327
  classDef shell fill:#D6E4F5,stroke:#4A78A8,color:#1D2327
  classDef core fill:#CDE8DC,stroke:#3F8A6B,color:#1D2327
```

## Simulated loads and the regression test

The regression test uses the same pipeline code as every other run. It only adds loads and comparisons.

```mermaid
flowchart LR
  regression["run_regression<br/>regression.py"]:::shell --> reset["reset<br/>simulator.py"]:::shell
  reset --> deliver
  subgraph each ["For each load"]
    deliver["deliver_next_load<br/>simulator.py"]:::shell --> run["run_pipeline<br/>pipeline.py"]:::shell
    run --> check["check_load<br/>regression.py"]:::shell
  end
  scripted["scripted_loads<br/>scenario.py"]:::core --> load["load<br/>generated.py"]:::core --> deliver
  check -->|"after the last scripted load"| tables["check_published_tables<br/>regression.py"]:::shell
  expected[("expected/*.txt")]:::outside --> tables
  classDef shell fill:#D6E4F5,stroke:#4A78A8,color:#1D2327
  classDef core fill:#CDE8DC,stroke:#3F8A6B,color:#1D2327
  classDef outside fill:#E6E8EB,stroke:#8A9299,color:#1D2327
```

## Checking and deploying the projects

```mermaid
flowchart LR
  sync["_sync<br/>cli.py"]:::ui --> dosync["sync<br/>projects.py"]:::shell --> sources["to_sources_yml<br/>interface.py"]:::core
  check["_check<br/>cli.py"]:::ui --> layers["layer_problems<br/>projects.py"]:::shell --> rules["boundary_problems<br/>boundaries.py"]:::core
  check --> release["release_problems<br/>projects.py"]:::shell --> version["version_problem<br/>interface.py"]:::core
  deploy["_deploy<br/>cli.py"]:::ui --> all["deploy_everything<br/>deploy.py"]:::shell
  all --> platform["deploy_platform<br/>deploy.py"]:::shell
  all --> project["deploy_project<br/>deploy.py"]:::shell --> register["register_compiled<br/>registration.py"]:::shell
  register --> definitions["definitions_from<br/>definition.py"]:::core
  register --> units["source_units_from<br/>registry.py"]:::core
  all --> worker["deploy_worker<br/>deploy.py"]:::shell
  all --> app["deploy_ui<br/>deploy.py"]:::shell
  classDef ui fill:#E9DDF5,stroke:#7A5BA6,color:#1D2327
  classDef shell fill:#D6E4F5,stroke:#4A78A8,color:#1D2327
  classDef core fill:#CDE8DC,stroke:#3F8A6B,color:#1D2327
```

## Every file

### `core/`: decisions

| File | What it decides |
|---|---|
| `model.py` | Nothing. It defines the values that everything else passes around, such as `Batch`, `Project` and `PlatformState`. |
| `gate.py` | Whether a landed batch is fit to read, or is held, and why. |
| `planner.py` | What to run next, in which order, and what has to wait. |
| `attention.py` | What needs a person, and the words that explain it. |
| `agent_brief.py` | What a coding agent is told about an open item, including what it may not do. |
| `interface.py` | What a project promises its readers, and whether a change breaks that promise. |
| `boundaries.py` | Whether a dbt project keeps to its layer. For example, only `xref_` models join Silver tables. |
| `registry.py` | How a compiled dbt project translates into projects, source units and reads. |
| `definition.py` | How a model is made, for the **dbt** tab of the Catalogue. |
| `model_draft.py` | The SQL and description behind the choices on **Build a model**, and which choices make sense. |
| `gold_scaffold.py` | The files of a new Gold project or table, and reasons to refuse it. |
| `source_scaffold.py` | The Silver files for a new source table. |

### `shell/`: actions

| File | What it does |
|---|---|
| `database.py` | The few ways to talk to Snowflake. Everything else in `shell/` goes through it. |
| `state.py` | Reads the current situation into the values from `model.py`. |
| `worker.py` | Takes requests from the app and carries them out one at a time. |
| `pipeline.py` | Runs Silver and Gold, and records every step. |
| `dbt_runner.py` | Starts dbt, in Snowflake or on a laptop. |
| `decisions.py` | Lists the open items and records what a person decided, with the reason. |
| `onboarding.py` | Creates a Gold project, or saves a table in one. |
| `deploy.py` | Puts the databases, dbt projects, worker and app into Snowflake. |
| `registration.py` | Writes what exists into the `REGISTRY` tables. |
| `projects.py` | Compiles and checks the project folders, and keeps `framework/` up to date. |
| `simulator.py` | Lands the simulated loads, and resets the simulation. |
| `regression.py` | Plays every load and compares the results with what was expected. |
| `offline.py` | Sets up the whole platform on a laptop, without Snowflake. |

### `simulation/`: the source systems

| File | What it holds |
|---|---|
| `scenario.py` | Reads the nine scripted loads from `loads/`. |
| `generated.py` | Makes ordinary business days after those, always the same ones. |
| `units.py` | Where each source system lands its data. |

### `ui/`: the app

| File | What it does |
|---|---|
| `streamlit_app.py` | Sets up the menu and the pages. |
| `common.py` | What all pages share: the connection, requests to the worker, progress and status colours. |
| `offline.py` | Runs the app on a laptop. |
| `views/` | One file for each page, named after the page. |

Two files stand on their own. `cli.py` holds the commands for engineers and CI. `resources.py` reads the SQL
and other files that travel inside the package.
