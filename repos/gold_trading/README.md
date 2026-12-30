# Trading

Owned by commercial analytics. How well products sell compared with the stock held. This is a cross-domain project: it reads the published
tables of Sales and Inventory, and never works out a sale or a stock level for itself.

| Folder | What goes there |
|---|---|
| `models/intermediate` | Steps on the way, and the checks on them. A failed check keeps yesterday's published tables. |
| `models/published` | What others may read. Every column has a type and a description. |
| `framework` | Generated. The tables this project may use, with descriptions. Do not edit. |

`framework.yml` lists what this project reads. To add a model, choose **Draft a model** in the app.
