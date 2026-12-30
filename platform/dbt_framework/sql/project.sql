-- One dbt project: its database, and a role that can write there and nowhere else.
-- Reading other projects is granted separately, one project at a time, from reads_from.

create database if not exists {{env}}_{{project}};
-- Managed access: the framework decides who may read published tables, not the role that builds them.
create schema if not exists {{env}}_{{project}}.PUBLISHED with managed access;
create schema if not exists {{env}}_{{project}}.WORK;

create role if not exists {{env}}_{{project}}_BUILD comment = 'Builds the dbt project {{project}} in {{env}}';
grant role {{env}}_{{project}}_BUILD to role {{owner_role}};

grant usage on warehouse {{env}}_WH to role {{env}}_{{project}}_BUILD;

grant usage, create schema on database {{env}}_{{project}} to role {{env}}_{{project}}_BUILD;
grant usage, create table, create view on schema {{env}}_{{project}}.PUBLISHED to role {{env}}_{{project}}_BUILD;
grant usage, create table, create view on schema {{env}}_{{project}}.WORK to role {{env}}_{{project}}_BUILD;
grant usage, create schema on database {{env}}_SANDBOX to role {{env}}_{{project}}_BUILD;

grant usage on database {{env}}_CONTROL to role {{env}}_{{project}}_BUILD;
grant usage on schema {{env}}_CONTROL.OPS to role {{env}}_{{project}}_BUILD;
grant insert on table {{env}}_CONTROL.OPS.NODE_RESULT to role {{env}}_{{project}}_BUILD;
