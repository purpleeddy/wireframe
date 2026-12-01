# Format: catalog

The items of a project as a table, a tab per group. Read before writing `items.json` or the `catalog` outline in `project.json`, when `build` reports `no_match`, and before publishing a document in this format.

## What it is for

A reviewer goes through the items of one group, compares them by their fields, narrows them with a filter, and unfolds a row to see what it rests on. It suits items of one kind that share fields: rules with a status, requirements with an owner, decisions with a date. Use `treemap` beside it when the grouping itself is under review; both read the same `items.json`, and each links to the same item on the other page. It is a fact format (provenance.md).

| Part | Shows |
|---|---|
| Tabs | One per group, with its number of rows. Under the tabs, the line that says what the open group is |
| Row | The item's label over the groups between the tab and the item, one cell per column, then the basis line |
| Detail | A row unfolds in place: what the item is, what in it is the author's own, each source row with what it supports and its limit, related items. Several rows can be open; "Unfold all" opens every row that shows |
| Filters and search | A list per filter and one search box. A row shows when it holds every word typed and has the value chosen in each filter. The status line says how many rows of the tab show |
| Cards | In a window under 900px a row is a block of its own, each value after its column head |

Keys: ← → Home End move between the tabs; a row unfolds with Enter or Space on its label. A link `#catalog/<item id>` opens the tab of that row, clears the search and the filters, and unfolds the row; `#catalog/<tab id>` opens a tab. A printed copy carries every tab with every row unfolded, whatever the screen showed.

## Outline

```json
"outline": {
  "catalog": {
    "intro": "The rules as rows, one tab per area.",
    "tabs": ["booking", "using", "account"],
    "columns": ["Applies to", "Status"],
    "filters": [{"field": "Status", "values": ["In force", "Under review", "Planned"]}, "Applies to"]
  }
}
```

| Field | Value |
|---|---|
| `title` | Optional heading of the page. The document title is used without it |
| `intro` | Optional line under the heading |
| `tabs` | Ids of items. Each is a tab named by its `label` and described by its `what`; its rows are the items under it that have nothing under them, in the order of `items.json`. One tab draws no tab strip |
| `columns` | Names of `fields`, in column order. A row without the field shows a dash |
| `filters` | Each a field name, or `{"field", "values"}` to set the order of the values. Without `values` they come in the order the rows give them |

The items are written in `src/items.json`; spec.md, section 16, gives the fields. A field's name is its column head, so it is written as a reader should see it.

## What the build checks

Nothing the page offers may come up empty, so `no_match` fails the build when:

| The outline | And |
|---|---|
| names a tab | nothing stands under that item |
| names a column or a filter | no row has that field |
| lists a filter value | no row has it |
| lists filter values | a row has a value the list leaves out: that row could not be filtered to |

A tab that stands under another tab is a `spec` error, since a row belongs to one tab. An item that is neither a row, nor a group above a row, nor in the tree, is listed by `unplaced_item`.

A value fits somewhere in the catalog, not in every tab: a filter keeps its value when the tab changes, and a tab with no row of that value says that no row matches.

## Writing a catalog

- A tab is a group a reviewer would ask for by name. Three to five tabs read at a glance; more are a level to fold into groups.
- Keep to two or three columns. A column is worth its width when a reviewer compares rows by it; what is read one row at a time belongs in `what`.
- Write a field's values from a short fixed set ("In force", "Planned"), spelled the same in every item. A filter turns each spelling into a choice, and `values` is where a stray one is caught.
- Filter on what narrows the list for a real question: a status, an owner, a kind. A filter with one value, or with a value per row, narrows nothing.
- A label states the item in one line; the row's detail starts with `what`, so do not repeat the label there (`purpose_restates_label`).
- An item with an `own` entry and no source shows "Own" in the last column. Leave it so: the column exists to show that share.

## What to check

The loop of verification.md applies; this format adds:

1. Read `unplaced_item` if it appears.
2. In the file: each tab holds the rows of its group; each filter value leaves the rows that have it; a row unfolds to source rows that state a limit; the link in a detail leads to the same item in the tree.
3. Narrow the window below 900px: every row is a card, and each value still has its column head.
