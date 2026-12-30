# The pipeline stopped or does not start

## A run stopped without finishing

It was cancelled, it timed out, or the warehouse was suspended. Choose **Run again**. A batch counts
as read only after Silver has finished with it, so nothing is lost and nothing is read twice.

## Requests stay on "Waiting"

The worker is not picking them up. In Snowsight, look at the last runs of the task:

```sql
select state, error_message, scheduled_time
from table(DEMO_CONTROL.information_schema.task_history(task_name => 'WORKER'))
order by scheduled_time desc
limit 5;
```

| Message | What to do |
|---|---|
| Warehouse cannot be resumed, resource monitor | The spending limit is reached. An account administrator raises it. |
| Module not found | The worker was deployed incompletely. Deploy the environment again. |
| Insufficient privileges | The role that owns the task lost a grant. Deploy the environment again. |

Then wake the worker: `execute task DEMO_CONTROL.APP.WORKER;`

## Nothing runs in the morning

The task is created suspended. Switch the schedule on with
`alter task DEMO_CONTROL.APP.WORKER resume;` and off again with `suspend`. It runs at 06:00 New
Zealand time.
