# Rows were left out

Silver could not accept some rows. A key was missing, or a value could not be converted, such as the
word "two" in a quantity. The other rows in the batch went through.

## What Silver shows meanwhile

- If an earlier good version of the record exists, Silver keeps showing it.
- If the record is new, it is missing. Anything that depends on it is incomplete. An order can be
  missing a line, for example.

## Steps

1. Choose **Show the rows** on the item. Each row has its batch, its key and the reason.
2. Send the list to the owner and ask for a correction at the source. Do not change Bronze by hand:
   the next delivery would undo it, and the record of what was sent would be lost.
3. When a good version arrives in a later batch, the item closes by itself.
4. If no correction will come, for example for a test record, choose **Decide**, then **Acknowledge**,
   and say why. The item opens again if other rows of the same table are left out.

## If many rows fail for the same reason

The source has probably changed a format. Change how the staging model reads the column instead of
asking for corrections. A date format, for example, is the second argument of `typed()`.
