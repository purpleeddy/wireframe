# Format: wireflow

One task as a map: its screens are the nodes, and an arrow runs from each control to the screen it leads to. Read before writing the `wireflow` outline in `project.json`, when `build` reports `flow_route`, `flow_unplaced` or `flow_wide`, and before publishing a document in this format.

## What it is for

A reviewer sees a task whole: where it starts, which control leads on from each screen, where it can go another way, where it ends. On a phone the path is what gets reviewed, so a phone project starts here; the format works on every canvas.

A walkthrough narrates one path, a step at a time. A map narrates nothing and shows the branches and the states at once. Use `screens` beside it for the note of each element.

The page shows the maps of the outline one under the other:

| Part | Shows |
|---|---|
| Map | The frames at thumbnail size on the grid the outline declares, and one drawing of arrows, marks and labels over them. A frame opens its single view, which returns to its node |
| Legend | One line: what the marks, the open arrowhead and the dashed box mean |
| Arrows as a list | Folded. One row per arrow: from, action, gesture, transition, to, condition. It is what a printed page and a screen reader carry |

A frame is stored once in the file however many maps show it. A map is shown at full size in a wide window, at three quarters and at half size in narrower ones; what still does not fit scrolls sideways inside the map's own box (design-language.md 'Document layer' says why only maps and diagrams scroll).

## Outline

```json
"outline": {
  "wireflow": {
    "intro": "Each task as a map.",
    "maps": [
      {
        "id": "book-a-seat",
        "title": "Book a seat",
        "intro": "From opening the app to a booked seat.",
        "lanes": [
          {"title": "Book a seat", "cells": [{"entry": "launch"}, "rooms", "seats", "book", "booked"]},
          {"title": "Other ways", "cells": [null, ["rooms-loading", "rooms-offline"], null, "seats-full", "seat-gone"]}
        ],
        "edges": [["rooms", "Open room"], ["seats", "Book seat"], ["seats", "16:00"], ["book", "Confirm too late"]]
      }
    ]
  }
}
```

| Field | Value |
|---|---|
| `intro` | Optional line under the document title |
| `maps[].id` | Lower-case letters, digits and hyphens. It is part of links |
| `maps[].title`, `maps[].intro` | The map's name, and an optional line under it |
| `maps[].lanes` | The rows of the grid, top to bottom: an optional `title` and `cells`, left to right. Cells at the same position in each lane share a column |
| `maps[].edges` | The links to draw, each `["<screen id>", "<link label>"]`. A third item names the `ref` of the element the arrow starts at, when elements of different references perform the link |
| `maps[].scale` | Optional, 0.2 to 1. The default is 0.5 for frames of a touch canvas and 0.25 for a pointer canvas |

A cell is one of:

| Cell | Holds |
|---|---|
| `null` | Nothing |
| `"<screen id>"` | One frame |
| `["<id>", "<id>"]` | A stack: screens of one family, side by side inside a hair outline. A family is a screen with its states and views; the screen itself comes first when it is in the stack |
| `{"entry": "<key>"}` | An entry of `app.entries` (spec.md, section 2) as a box. The arrow to its target is drawn without being listed |

- A screen is placed once on a map, and may be placed on several maps.
- An edge whose target is on the same map is an arrow. One whose target is on another map ends in a stub: a dashed box that names the screen and that map, and links to it. A target that no map places is a `spec` error.
- A link that is not listed is not drawn. List the links that carry the task: a tab bar alone would add an arrow to every screen.
- A map shows the first screen of each frame. An element below the fold cannot start an arrow; take the edge from a state scrolled to it.
- A cell, an entry or an edge of something that exists on another canvas only (`on`: canvas-profiles.md, section 14) is passed over. A column left with nothing in any lane closes, and a map left with no screen at all is not shown. So one outline serves each platform.

## How a map is laid out

The engine computes every position from the outline. Nothing is placed by hand, an edit moves only what it names, and the same outline gives the same bytes.

- A column is as wide as its widest cell. Nodes are centred in their column and share one top line in their lane.
- Arrows run in the gutters between columns and the channels between lanes, on tracks 16 apart and 8 from the edge of the gutter. A gutter is as wide as the labels and the tracks in it need, and never narrower than 48.
- An arrow leaves its frame from the element that performs the link and ends on the side of its target that faces it:

| The target is | The arrow |
|---|---|
| In the next column, at a height the target also has | One straight line |
| In the next column or in the same one | Turns once in the gutter and ends near the top of the target's side |
| Further away | Goes round by a channel: over its lane when it leads onward, under it when it leads back, between the two lanes when they differ. It leaves by the side its mark is nearer to, so the line does not strike through the frame |

- A control in the way can send the arrow out by the other side, which then goes round (design-language.md 'Maps').

- A label stands where its arrow leaves its frame, above the line; the second of two arrows from one element has its label below.
- The map is routed twice: once to count the tracks each gutter and channel needs, then again at the sizes that follow. The second pass has to make the choices of the first.

## What an arrow says

| Part | Drawn as |
|---|---|
| Start | A dot on the edge of the control that is tapped. A ringed dot for another gesture. A clock at the frame's side for a link with `"gesture": "auto"`, which nothing touches |
| Label, first line | The link's label in bold. A gesture other than a tap stands before it ("Swipe left · Show Cancel"). A transition word stands after it only where the frames do not show it: `replaces`, `leaves the app`, and `back` for a return that ends neither on the screen under its source nor where an arrow of this map came from |
| Label, second line | The link's `condition`, in mute |
| Line and head | Ink with a solid head for a step onward. Thinner, in mid, with an open head for a link whose transition is `back` |
| End | The target's side, or a stub |

Nothing is written for a tap or for a push: most arrows carry the action alone, so the rare swipe and the rare return stand out. design-language.md, "Maps", gives the reason for each mark.

## Writing a map

- One task per map. The main path runs left to right in the first lane.
- What can go another way goes in a lane below, one column to the right of the step it leaves. Every arrow then still reads onward and none points up.
- An entry goes in the first column of the lane it starts.
- Stack the states nothing leads to: loading, offline, empty. A state that is a step of the task (the keyboard up, a row swiped aside) takes a cell of its own, because an arrow leaves a stacked frame in a straight line only at the end of its stack.
- Leave out the way back to where the reader came from; a push implies it. List a link back when it ends somewhere else.
- Keep conditions short. A label widens its gutter, and the map with it.
- `flow_wide` warns above eight frames in a lane. Split the task into two maps; the link between them becomes a stub on one and a first frame on the other.

## When an arrow cannot be placed

`flow_route` names the edge and what it would touch. The engine does not bend an arrow round a collision or shrink a label, since each such device makes the next map harder to read. The fix is in the outline.

| The message says | Usual cause | Fix |
|---|---|---|
| it would touch the arrow … | Two controls at one height send arrows out by the same side, and the control is too low to hold two lines 8 apart | Draw one of the two on another map, or drop the edge the task does not need |
| its label would cover … | Three arrows leave one side of a frame within a few lines of each other | The same |
| both ends stand inside groups in lanes that do not meet | Source and target are both inside stacks, two lanes apart | Give one of them a cell of its own |
| its text needs … more lines than the box holds | An entry's text is longer than three lines of its box | Shorten the text |

## What to check

The loop of verification.md applies; this format adds:

1. `flow_unplaced` lists the screens that are on no map: place them, or be able to say why a map leaves them out.
2. `png <folder> --map` writes `map-<id>.png` for each map. Open each at full size: follow every arrow from its mark to its head, read every label, and look for a frame a reader would expect and not find.
3. In the file: each map reads as one task from its entry to its end; a frame opens its single view and the way back returns to the node; the folded list says what the map shows.
