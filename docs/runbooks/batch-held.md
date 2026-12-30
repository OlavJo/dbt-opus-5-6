# A batch is held

The gate found a problem that would do damage if Silver read the batch. Silver keeps the previous
batch, and later batches from the same unit wait. Other units are not affected.

## Find out which problem it is

| The item says | Most likely cause |
|---|---|
| The source sent 4 rows but 3 landed | The load was cut off part way. |
| The copy has far fewer rows than the last one | The extract at the source was cut short. |
| The table no longer has a column | The source system was changed. |
| Batch 6 has not arrived | A delivery was lost between source and landing. |
| The loader marked it as FAILED or LOADING | The load is still running, or it stopped. |

Open **Loads**, choose the unit and the batch, and look at the rows that landed.

## Decide

1. **Ask the owner to resend the batch.** This is almost always right. Once the complete batch has
   landed under the same number, the next run picks it up. Nothing else is needed.
2. **Accept the batch** only when the owner confirms that it is right as it is. An example is a planned
   clean-up that really did remove most of the records.
3. **Skip the batch** when it will never be right.
   - Full copies are safe to skip, because the next copy replaces them.
   - Change records and new-row deliveries are not. Skipping one loses its changes for good.

Use **Decide** on the item and give a reason. The reason is kept.

## Check

The item goes away after the next run, and **Loads** shows the batch as "In Silver" or "Skipped".
If batches were waiting, that run contains one Silver step for each of them.

## If a column has gone

A resend will not help. Silver has to be changed before it can read the table again. Remove the column
from the staging model and the source file, and check who uses it under **Catalogue**, **Used by**.
Removing a published column is a breaking change: see [Change Silver safely](change-silver.md).
