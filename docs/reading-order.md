# Reading the code

An order for reviewers. Each step builds on the one before.

1. **One load.** `platform/dbt_framework/simulation/loads/load_04.yml`. What arrives, and what should happen.
2. **One Silver entity,** from start to finish, in `repos/silver`:
   `models/staging/shop/stg_shop__product.sql`, `models/entities/shop_product.sql`,
   `snapshots/shop_product_snapshot.yml`, `models/published/product_history.sql`, `models/published/product.yml`.
   Every other entity follows the same pattern. `shop_customer.sql` adds a second table.
3. **The Silver macros** in `repos/silver/macros`: `bronze.sql`, `typing.sql`, `latest.sql`, `snapshot_clock.sql`.
4. **One Gold project,** `repos/gold_sales`. Start with `int_sold_lines.sql` and `_intermediate.yml`.
5. **The decisions** in `platform/dbt_framework/core`: `model.py`, `gate.py`, `planner.py`, `attention.py`.
   Read each one beside its test in `platform/tests`.
6. **The rules between projects:** `interface.py` and `boundaries.py`, also in `core`.
7. **Doing it** in `platform/dbt_framework/shell`: `pipeline.py` first, then `state.py`, `worker.py` and
   `regression.py`.
8. **Snowflake objects and permissions:** `platform/dbt_framework/sql` and `shell/deploy.py`.
9. **The app** in `platform/ui`: `common.py`, then any page in `views`.

Generated files need no review: `repos/*/framework/` and `repos/*/profiles.yml`. A check in CI compares
them with their source.
