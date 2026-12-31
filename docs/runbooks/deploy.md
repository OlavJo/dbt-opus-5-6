# Set up or deploy an environment

## Once per Snowflake account

An administrator creates the role and user that own the framework. It does not need to be an account
administrator afterwards.

```sql
use role accountadmin;
create role FRAMEWORK_OWNER;
grant create database, create warehouse, create role, execute task on account to role FRAMEWORK_OWNER;
create user FRAMEWORK_DEPLOY type = service default_role = FRAMEWORK_OWNER;
grant role FRAMEWORK_OWNER to user FRAMEWORK_DEPLOY;
alter user FRAMEWORK_DEPLOY add programmatic access token DEPLOY role_restriction = 'FRAMEWORK_OWNER';
```

Snowflake asks for a network policy on this user before the token works, unless an authentication
policy says otherwise. A resource monitor on the warehouses is recommended.

## From a laptop

```bash
pip install -r platform/requirements.txt
export SNOWFLAKE_ACCOUNT=... SNOWFLAKE_USER=... SNOWFLAKE_ROLE=... SNOWFLAKE_TOKEN=...
cd platform
python -m dbt_framework.cli deploy DEMO    # the environment people use, with the UI
python -m dbt_framework.cli deploy CI      # the regression test
```

Deploying again is safe: it updates what is there and leaves data alone. **Home** then shows which
projects changed. Choose **Run the pipeline** to build them, or wait for the next run.

## From GitHub

`.github/workflows/deploy.yml` does the same when it is started by hand. It needs the four values above
as repository secrets.

## Give people access

```sql
grant role <a role you create for them> to user ...;
grant usage on database DEMO_CONTROL to role ...;
grant usage on schema DEMO_CONTROL.APP to role ...;
grant usage on streamlit DEMO_CONTROL.APP.FRAMEWORK to role ...;
```

The app works with the rights of its owner, so anyone who can open it can also start runs and record
decisions. Give it to people you would trust with that.
