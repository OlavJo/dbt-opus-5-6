-- Let one role read everything in one schema, now and later. The schema has managed access.

grant usage on database {{database}} to role {{reader}};
grant usage on schema {{database}}.{{schema}} to role {{reader}};
grant select on all tables in schema {{database}}.{{schema}} to role {{reader}};
grant select on future tables in schema {{database}}.{{schema}} to role {{reader}};
