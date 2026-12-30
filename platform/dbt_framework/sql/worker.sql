-- The worker: one task that calls one procedure. It runs as the caller because Snowflake allows
-- EXECUTE DBT PROJECT only in caller's rights procedures.

create or replace procedure {{env}}_CONTROL.APP.RUN_WORKER(environment varchar)
    returns varchar
    language python
    runtime_version = '3.11'
    packages = ('snowflake-snowpark-python', 'pyyaml')
    imports = ('@{{env}}_CONTROL.APP.CODE/dbt_framework.zip')
    handler = 'dbt_framework.shell.worker.run_in_snowflake'
    execute as caller;

-- Created suspended, so nothing runs on a schedule until someone resumes it. The UI can still wake it.
create or replace task {{env}}_CONTROL.APP.WORKER
    warehouse = {{env}}_WH
    schedule = 'USING CRON 0 6 * * * Pacific/Auckland'
    allow_overlapping_execution = false
    user_task_timeout_ms = 3600000
    as call {{env}}_CONTROL.APP.RUN_WORKER('{{env}}');
