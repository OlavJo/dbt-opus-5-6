# Sales

Owned by sales analytics. Who bought what, and for how much. The rule for what counts as a sale is in
`models/intermediate/int_sold_lines.sql`. The agreed product groups are in `seeds/category_group.csv`.

| Folder | What goes there |
|---|---|
| `models/intermediate` | Steps on the way, and the checks on them. A failed check keeps yesterday's published tables. |
| `models/published` | What others may read. Every column has a type and a description. |
| `framework` | Generated. The tables this project may use, with descriptions. Do not edit. |

`framework.yml` lists what this project reads. To add a model, choose **Draft a model** in the app.
