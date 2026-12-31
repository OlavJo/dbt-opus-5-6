-- The control database: what is registered, what ran, and what people decided.
-- {{env}} is the environment, for example DEMO or CI. Every statement can be run again safely.

create schema if not exists {{env}}_CONTROL.REGISTRY;
create schema if not exists {{env}}_CONTROL.OPS;
create schema if not exists {{env}}_CONTROL.APP;

-- Registry: replaced when a project is deployed or onboarded.

create table if not exists {{env}}_CONTROL.REGISTRY.PROJECT (
    project varchar, layer varchar, title varchar, owner varchar, purpose varchar,
    reads_from varchar, interface_version varchar, is_enabled boolean, deployed_at timestamp_ntz
);

create table if not exists {{env}}_CONTROL.REGISTRY.SOURCE_UNIT (
    unit varchar, title varchar, owner varchar, database_name varchar, schema_name varchar,
    expected_every_hours number(10,0)
);

create table if not exists {{env}}_CONTROL.REGISTRY.SOURCE_TABLE (
    unit varchar, table_name varchar, load_pattern varchar, key_columns varchar, columns varchar
);

create table if not exists {{env}}_CONTROL.REGISTRY.PUBLISHED_MODEL (
    project varchar, model varchar, description varchar, grain varchar, key_columns varchar
);

create table if not exists {{env}}_CONTROL.REGISTRY.PUBLISHED_COLUMN (
    project varchar, model varchar, position number(10,0), column_name varchar, data_type varchar, description varchar
);

create table if not exists {{env}}_CONTROL.REGISTRY.MODEL_READ (
    project varchar, model varchar, reads_project varchar, reads_model varchar
);

-- What a model is made of, for the Catalogue. built_from is separated by commas.
create table if not exists {{env}}_CONTROL.REGISTRY.MODEL_DEFINITION (
    project varchar, model varchar, kind varchar, has_contract boolean, sql_path varchar, sql_text varchar,
    yml_path varchar, yml_text varchar, built_from varchar
);

create table if not exists {{env}}_CONTROL.REGISTRY.SETTING (
    name varchar, setting_value varchar
);

-- Operations: only ever added to, apart from the status of a run or request while it is open.

create table if not exists {{env}}_CONTROL.OPS.RUN_REQUEST (
    request_id varchar, kind varchar, arguments varchar, requested_by varchar, requested_at timestamp_ntz,
    status varchar, message varchar, finished_at timestamp_ntz
);

create table if not exists {{env}}_CONTROL.OPS.PIPELINE_RUN (
    run_id varchar, reason varchar, requested_by varchar, status varchar, message varchar,
    started_at timestamp_ntz, finished_at timestamp_ntz
);

create table if not exists {{env}}_CONTROL.OPS.STEP_RUN (
    step_id varchar, run_id varchar, step_no number(10,0), project varchar, status varchar, batches varchar,
    message varchar, started_at timestamp_ntz, finished_at timestamp_ntz
);

create table if not exists {{env}}_CONTROL.OPS.PROCESSED_BATCH (
    unit varchar, batch_seq number(38,0), step_id varchar, processed_at timestamp_ntz
);

create table if not exists {{env}}_CONTROL.OPS.NODE_RESULT (
    step_id varchar, project varchar, node_name varchar, resource_type varchar, attached_to varchar,
    status varchar, failures number(38,0), message varchar, explanation varchar, failing_rows_sql varchar,
    execution_seconds number(12,3), recorded_at timestamp_ntz
);

create table if not exists {{env}}_CONTROL.OPS.OPERATOR_ACTION (
    item_key varchar, action varchar, actor varchar, reason varchar, evidence varchar, acted_at timestamp_ntz
);

create table if not exists {{env}}_CONTROL.OPS.REGRESSION_CHECK (
    run_at timestamp_ntz, load_number number(10,0), check_name varchar, expected varchar, actual varchar, passed boolean
);
