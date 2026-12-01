# Format: sitemap

The pages, tabs, sheets, dialogs and states of a product as one indented tree, each node linked to its frame. Read before writing the `sitemap` outline in `project.json`, when `build` reports `sitemap_unplaced`, `tree_depth` or a problem under `outline.sitemap`, and before publishing a document in this format.

## What it is for

A reviewer sees where everything stands: which pages the product has, what each one opens, which states it can be in. A site map answers "what is there, and under what"; `wireflow` answers "how does a task move through it". It is a mock format (provenance.md): the tree describes a design, in the words the screens already carry.

| Part | Shows |
|---|---|
| Indented tree | A row per node, a step further in for each level. After the name stands the word for what the node is: Page, Tab, View, State, Sheet, Dialog or Group. The name of a page, a tab or a group is bold. Two levels show at first; the box before a name unfolds what stands under it |
| Line under a row | A name unfolds it: one line that says what the node is for. While it shows, the row ends in a link to the node's frame. "Explanations" unfolds every line at once |
| List | Folded under the tree: the same nodes as a nested list, each with its kind, its line and its link. It is what a screen reader can rely on |

Keys inside the tree: ↑ ↓ move from row to row, → unfolds a branch or goes to its first node, ← folds it or goes to the node above, Home and End go to the first and last row, Enter or Space unfolds the line of a node. A link `#sitemap/<node>` shows a node with its line unfolded, however deep it stands; a node is numbered by its place, such as `2.1.3`. A frame opened from a node returns to it. In print every branch and every line is unfolded.

## Outline

```json
"outline": {
  "sitemap": {
    "intro": "Where each page, sheet and state of the service stands.",
    "nodes": [
      {"screen": "rooms", "nodes": [
        {"screen": "seats", "nodes": [
          {"screen": "book"},
          {"screen": "seats-full", "label": "Block full"}
        ]}
      ]},
      {"label": "Account", "kind": "page", "note": "Library card, reminders and signing out. Planned: no frame is drawn yet."}
    ]
  }
}
```

| Field | Value |
|---|---|
| `title` | Optional name of the top node and heading of the page. The document title is used without it |
| `intro` | Optional line under the heading |
| `nodes` | The top nodes, each with the nodes under it |

A node is one of:

| Node | Holds |
|---|---|
| `"<screen id>"` | A screen with nothing under it |
| `{"screen": "<id>", "nodes": […]}` | A screen. Its name is the screen's title, its kind the screen's mode, its line the screen's `purpose`. `label` gives it a shorter name, `note` another line |
| `{"tab": "<key>", "nodes": […]}` | A tab of `app.tabs` (spec.md, section 2): the tab's label, with the screen the tab opens |
| `{"label": …, "kind": …, "note": …}` | A node with no frame; all three are required. `kind` is `page`, `view`, `state`, `sheet`, `dialog`, `tab`, or `group` for a heading over pages. Its row says "no frame", except for a group |

- A screen stands in one node.
- A node stands where the screens put it. A state or a view stands under the screen it derives from (`state_of`), a sheet or a dialog under the screen it opens over (`base`), a pushed page under the page it is pushed from (`nav.parent`): directly, or under a state of that screen. Anything else is a `spec` error that names both screens. A page that says none of this stands where the outline puts it.
- `sitemap_unplaced` warns when a built page stands in no node. States, sheets and dialogs may be left out.
- A screen the site map shows counts as shown, so `unplaced_screen` passes over it.
- A node whose screen is left out for another canvas (`on`) is passed over with the nodes under it.

## How the tree is laid out

The engine computes every position from the nodes. Nothing is placed by hand, and the same nodes give the same picture.

- Every name is measured with the pinned font at 14px, bold for a page, a tab or a group.
- A level stands 22 further in than the one above it. Rows are 26 apart; a top node that follows another gets 10 more above it.
- The fold box of a branch stands before its name. A connector drops from the box and turns to each node under it.
- The line under a row is set at 13px on one line, 20 under its row; the rows below move down by as much.
- The link to the frame stands at the end of the row, after the word for the kind.

The page draws the tree as one SVG from these numbers and measures nothing itself; each text run carries its measured width as `textLength`. The controls above the tree are as wide as the tree. `png` writes `sitemap.png`, the engine's own drawing with every branch and every line unfolded.

## Limits

| Limit | Value | Problem |
|---|---|---|
| Levels | 6, the top node included | `tree_depth` names the deepest node |
| One name | 300px: about 45 Latin letters or 25 Hangul syllables | `text_fit` names the node, with both widths |
| The whole tree | 1224px, the width of a page of the document | `text_fit` names the node whose row or line ends furthest right, and how much to cut |

A level costs an indented tree one step, not a column, so it holds one level more than a tree by level. The line under a row has to fit on one line beside its indent: about 180 Latin letters at the top level.

## Writing a site map

- The top nodes are what the product's own navigation offers first: its tabs, or the entries of its menu.
- Under a node, put pages first, then sheets and dialogs, then states. With two levels showing, a reader then meets the places before the conditions.
- Give a state a short name of its own (`"label": "Block full"`). Its title repeats the page it stands under.
- Leave the line of a node to the screen's `purpose`. Write `note` only where the tree needs another emphasis.
- A place that is planned and not drawn gets a node with its own words. The row then says that no frame exists, which is more candid than leaving the place out.
- Leave out the states nobody would look for in a tree: loading, empty, offline. The frames show them; `screens` lists them under their page.
- One product per site map. A tree that needs a seventh level is several products, or a task written as structure: draw the task as a `wireflow`.

## What to check

The loop of verification.md applies; this format adds:

1. `sitemap_unplaced` lists the pages that stand in no node: place them, or be able to say why they are left out.
2. `png`, then open `sitemap.png`: the first level names what the product's navigation offers, every name reads without the row above it, and each line says what its node is for.
3. In the file: unfold a branch, select a name, follow its link to the frame and come back, press "Explanations", open the list.
