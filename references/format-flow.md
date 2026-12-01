# Format: flow

A process or a structure as a diagram of boxes and arrows, in the same grey language as the frames. Read before writing `src/flows.json` or the `flow` outline in `project.json`, when `build` reports `flow_route`, `flow_wide` or a problem that starts with `flow "<id>"`, and before publishing a document in this format.

## What it is for

A reviewer sees who does what, in which order, and where it can go another way; or, for a structure, which parts there are and what passes between them. A box opens to what it says and what it rests on.

Use it inside a wireframe document, beside the frames or the facts it explains, or when this look is asked for. For a diagram that stands alone (a sequence of messages, an entity model, an architecture drawing), a diagram tool made for that kind draws it better and faster; this format has one shape, a fixed grid and no notation of its own.

It is not `wireflow`: a wireflow's nodes are frames and its arrows are the links the screens declare. A flow has no frame; its boxes are written in `flows.json`.

The project's `data` decides what kind of document it is (provenance.md). With `"data": "fictional"` it is a mock: a box may say what it rests on and need not. With `"data": "factual"` every box and every arrow has a source row or an `own` entry, or the build fails.

The page shows the diagrams of the outline one under the other:

| Part | Shows |
|---|---|
| Diagram | One drawing: lanes, boxes, arrows and their labels. A box opens its note: who acts, what happens, what is the author's own, each source row with what it supports and its limit, and where the box leads |
| Legend | One line: what the number, the grey box, a dashed line and the open arrowhead mean |
| Steps | The numbered boxes in their order, each with who acts and what happens |
| Arrows as a list | Folded. One row per arrow: from, label, to, condition, and what it rests on. It is what a printed page and a screen reader carry |

A diagram is shown at its own size and scrolls sideways inside its box in a narrower window, as a map does. `#flow/<diagram>/<box>` shows a diagram with the note of that box open.

## flows.json

```json
{
  "book-a-seat": {
    "title": "Booking a seat and taking it up",
    "intro": "From wanting a seat to sitting in it.",
    "lanes": [
      {"title": "Reader", "cells": ["want", "pick", null, "confirm"]},
      {"title": "Service", "cells": [null, null, "hold", null, "still", "book"]}
    ],
    "nodes": {
      "want": {"kind": "start", "label": "Wants a seat today"},
      "pick": {"label": "Picks a free seat", "what": "One seat is picked on the plan of the room.", "own": ["Picking on a plan and not from a list"]},
      "hold": {"label": "Holds the seat for 15 minutes",
               "sources": [{"id": "service-brief", "supports": "A seat chosen online is kept for 15 minutes.", "limit": "Sets the length only."}]},
      "confirm": {"label": "Confirms with the library card"},
      "still": {"kind": "decision", "label": "Seat still held?"},
      "book": {"label": "Records the booking"}
    },
    "edges": [
      ["want", "pick"], ["pick", "hold"], ["hold", "confirm"], ["confirm", "still"],
      ["still", "book", "Yes"],
      {"from": "still", "to": "pick", "label": "No", "condition": "The hold ran out", "own": ["Proposed"]}
    ],
    "groups": [{"title": "While the hold runs", "nodes": ["hold", "confirm", "still"]}]
  }
}
```

| Field | Value |
|---|---|
| The key | The diagram's id: lower-case letters, digits and hyphens. It is part of links |
| `title`, `intro` | The diagram's name, and an optional line under it |
| `lanes` | The rows of the grid, top to bottom: a `title` (who acts, or which layer) and `cells`, left to right. A cell is `null` or the id of a node. Cells at one position share a column |
| `nodes` | The boxes by id. Every node stands in exactly one cell |
| `edges` | The arrows, in the order they are routed |
| `groups` | Optional: `title` and the `nodes` it holds |
| `numbered` | `false` for a structure, whose boxes are no steps. The default numbers every step and decision in the order of `nodes` |

A node:

| Field | Value |
|---|---|
| `label` | What the box says, in two lines of 140px at most: about 40 Latin letters or 22 Hangul syllables |
| `kind` | `step` (the default), `decision`, `store`, `external`, `start`, `end` |
| `status` | `planned` or `optional`: the box is not there yet, or not always |
| `what` | One sentence for the note: what happens here. It must add to the label |
| `sources`, `own` | What the box rests on, as for an item (spec.md, section 16) |

An arrow is `["<from>", "<to>"]`, with a label as third item and a condition as fourth, or an object:

| Field | Value |
|---|---|
| `from`, `to` | Node ids |
| `label`, `condition` | What happens along the arrow, in bold, and when, in mute under it |
| `status` | `planned` or `optional` |
| `sources`, `own` | What the arrow rests on. Only the object form can say it |

## What is drawn

One box shape serves every kind, so a reader learns one thing. design-language.md 'Diagrams' gives each device and its reason; the fields above map onto it so:

| Field value | Device there |
|---|---|
| `kind: step` | Box, with no kind word |
| `kind: decision` | Decision: each way out is a labelled arrow |
| `kind: store` | Store |
| `kind: external` | Not there, with the word External: it is not part of the product |
| `kind: start`, `kind: end` | Start and end |
| `status: planned`, `status: optional` | Not there, on a box in its top row, on an arrow after its label |
| An arrow to an earlier column | Arrow: a return |

## How a diagram is laid out

The engine computes every position from the cells. Nothing is placed by hand, an edit moves only what it names, and the same file gives the same bytes. The grid and the router are those of a map (format-wireflow.md):

- A column is one box wide. Boxes of a lane share one top line.
- Arrows run in the gutters between columns and the channels between lanes, on tracks 16 apart, with right angles only. A gutter is as wide as the labels and the tracks in it need, and never narrower than 48.
- An arrow leaves by the side that faces its target and ends on the side that faces it: to the next column in one straight line or one turn, further away round by a channel. To a box in the same column it leaves and ends on the right side.
- An arrow leaves from the part of the side that looks toward the lane it leads to: the upper part for a lane above, the middle for its own lane, the lower part for a lane below. Three arrows leave a side at most, 22 apart, and three end on it, 16 apart.
- A label stands where its arrow leaves, above the line, or below when that place is taken.
- The diagram is routed twice, as a map is, and the second pass has to make the choices of the first.

## Limits

| Limit | Value | Problem |
|---|---|---|
| Label of a box | Two lines of 140px | `text_fit` names the node and the lines it needs |
| Arrows on one side of a box | Three leave, three end | `flow_route` names the arrow that found no place |
| Title of a group | 160px | `text_fit` |
| Columns | 12 | `flow_wide` warns: split the diagram |

A diagram of ten columns is about 2400px wide. That reads at full size on a wide screen and scrolls on a narrow one; a process longer than that is better told in two diagrams.

## Writing a diagram

- A lane is who acts: a person, a system, a place. For a structure, a lane is a layer.
- What follows a box stands one column to its right, in its own lane or another. An arrow then runs onward, and none turns back on the side it left.
- Leave the arrows of the plain order without a label: the boxes say the steps. Label the ways out of a decision, what crosses to another lane with a condition, and what is not obvious.
- Keep labels and conditions short. A label widens its gutter, and the diagram with it.
- One box does one thing. Two things joined by "and" are two boxes, or one with the second in `what`.
- A decision asks a question and its arrows answer it. A decision with one way out is a step.
- A group names what a block of neighbouring boxes has in common. It is a rectangle of cells that holds none but its own boxes.
- Put a store or an outside system in the lane of whoever uses it, in the column where it is used.
- Write `what` for every box that a reader may ask about, and say what each box rests on once the data is real.

## When an arrow cannot be placed

`flow_route` names the arrow and what it would touch. The engine does not bend an arrow round a collision or move a label.

| The message says | Usual cause | Fix |
|---|---|---|
| it would touch the arrow … | A fourth arrow on one side of a box, or two arrows that would run along each other | Move one of the two boxes to another cell, or take an arrow out |
| its label would cover … | Two labels of two lines each leave one side | Shorten a label to one line, or drop a condition |
| its label would cover the outline of a group | A long label inside a group, at its upper or lower edge | Shorten the label, or end the group a column earlier |

## What to check

The loop of verification.md applies; this format adds:

1. `png` writes `flow-<id>.png` for each diagram. Open each at full size: follow every arrow from its box to its head, read every label, and ask whether the lanes are the right ones.
2. In the file: open a box and close it, follow a link in its note to the next box, read the steps, open the list of arrows.
