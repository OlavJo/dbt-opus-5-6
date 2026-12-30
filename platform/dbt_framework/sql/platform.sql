-- One environment: its warehouse, databases and stages. Every statement can be run again safely.

create warehouse if not exists {{env}}_WH
    warehouse_size = xsmall auto_suspend = 60 auto_resume = true initially_suspended = true
    comment = 'dbt framework, environment {{env}}';

create database if not exists {{env}}_CONTROL comment = 'dbt framework: what is registered, what ran, what people decided';
create database if not exists {{env}}_SANDBOX comment = 'dbt framework: a safe place to try a change';
