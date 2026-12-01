# Format: treemap

The items of a project as one tree: the root at the left, a column per level, a row per leaf. Read before writing `items.json` or the `treemap` outline in `project.json`, when `build` reports `tree_depth` or a `text_fit` on an item, and before publishing a document in this format.

## What it is for

A reviewer sees a whole classification at once: what the parts are, what each contains, and which of the leaves rest on a source. It suits rules, features, requirements, decisions: anything that is a set of statements sorted into groups. Use `catalog` beside it when the items have fields to compare and filter. It is a fact format (provenance.md): a reader takes every item for a fact, so every item says what it rests on.

| Part | Shows |
|---|---|
| Tree | Every item as a label. A branch is bold and ends in a fold box; a leaf's row ends in its basis line, such as "Documented 1 · Own" |
| Detail | A label opens it: what the item is, its fields, what in it is the author's own, each source row with what it supports and its limit, related items. The item's id in the first line is its permanent link |
| Search | Marks every item that holds all the words typed, unfolds the way to each, and folds the branches that hold none. Clearing the box gives back the folds the reader had |
| List | Folded under the tree: the same items as a nested list, each with its basis line. It is what a screen reader can rely on |

Keys inside the tree: ↑ ↓ move from row to row, → unfolds a branch or goes to its first item, ← folds it or goes to the branch above, Home and End go to the first and last row, Enter or Space opens the detail. Closing the detail gives the focus back to the item. A link `#treemap/<item id>` shows the item with its detail open, even inside a folded branch.

## Outline

```json
"outline": {
  "treemap": {
    "intro": "Every rule a reader meets, from booking a seat to losing the right to book.",
    "levels": ["Service", "Area", "Topic", "Rule"]
  }
}
```

| Field | Value |
|---|---|
| `title` | Optional heading of the page. The document title is used without it |
| `intro` | Optional line under the heading |
| `levels` | One name per level of the tree, the root's first. They head the columns |
| `root` | The id of the item the tree starts at. Leave it out when `items.json` has one item without a parent |

The items, their parents and their basis are written in `src/items.json`; spec.md, section 16, gives the fields.

## How the tree is laid out

The engine computes every position from the items. Nothing is placed by hand, and the same items give the same tree.

- Every label is measured with the pinned font at 14px, bold for a branch.
- A level is a column. It starts where the widest label of the level before it ends, plus the room of a fold box and of a connector, so all items of a level share one left edge.
- A leaf has a row; rows are 26 apart. A branch stands on the row of its first item.
- A branch that follows a sibling gets 10 more above it, and another 12 for each level under it beyond the first; a leaf that follows a branch gets 10. The gaps are what groups the rows.
- A connector leaves a branch at its fold box, runs to the track of the next column, 22 before that column's labels, and turns there to each item. Every branch of a level uses the same track.
- The basis lines end at the right edge, under the head "Basis". A hair rule under the row of each leaf runs from its label to that edge.

The page draws the tree as one SVG from these numbers and measures nothing itself. Each text run carries its measured width as `textLength`, so a substituted font is squeezed or stretched to the same width and no label, box or connector moves. When a branch is folded, the page lays the rows out again with the same rule and the same gaps; columns, widths and tracks stay as built. `png` writes `treemap.png`, the engine's own drawing of the unfolded tree.

## Limits

| Limit | Value | Problem |
|---|---|---|
| Levels | 5, the root included | `tree_depth` names the deepest item |
| One label | 300px: about 45 Latin letters or 25 Hangul syllables | `text_fit` names the item, with both widths |
| The whole tree | 1224px, the width of a page of the document | `text_fit` names the widest label of the widest level and how much to cut |

Within the limits a tree fits a window of about 1300 without scrolling; how it is shown in narrower and wider windows is in design-language.md 'Trees'. `treemap.png` shows the measured width.

## Writing a tree

- A level holds one kind of thing, and its name says which. If the names are hard to find, the levels are mixed.
- A label is a statement or a name, on one line, that still makes sense read alone in a list of matches. The full wording goes to `what`.
- A group with one item under it is a level too many: move the item up.
- Order the items as a reader meets them or needs them, not by the alphabet. The order of `items.json` is the order of the tree.
- Give a group its `own` entry ("The grouping"), unless a source draws the same line. The page says once that grouping and order are the author's.
- `related` is for what a reader of this item needs next. A link to every sibling says nothing.
- A document of facts alone needs `project.json`, `items.json` and `sources.json`. Set `data` to `factual` once the items are real: `fictional` prints a notice of invented data on the picture and in the footer.

## What to check

The loop of verification.md applies; this format adds:

1. `unplaced_item` lists the items outside the tree: place them, or be able to say why they are left out.
2. `png`, then open `treemap.png`: every label reads on its own, each level holds one kind of thing, and the basis lines show which leaves rest on the author alone.
3. In the file: fold a branch and unfold it, search for a word, open an item and close it, follow a related item, open the list. In a narrow window the tree scrolls sideways.
