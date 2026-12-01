# Format: board

One screen at full size beside the reason for each of its zones. Read before writing the `board` outline in `project.json`.

## What it is for

A reviewer looks at a single screen and asks why it is laid out this way. The frame is on the left; on the right each zone has its title, its why, and the elements in it. Choosing an element opens its note. Use it to discuss one screen, or a few screens that do not need an order. For a product's worth of screens use `screens`. In a project drawn on two canvases the board shows the frame of each, side by side under the canvas names.

## Outline

```json
"outline": {
  "board": {
    "intro": "The seat map of one room, and why each part sits where it does.",
    "screens": ["seats"]
  }
}
```

| Field | Value |
|---|---|
| `intro` | Optional line under the document title |
| `screens` | The ids of the screens to show, each as its own board, in this order |

A project can use several formats: `"formats": ["screens", "board"]` adds the board page to the same file, and every format in the list becomes a page of the one navigation.

## What makes a board readable

- The zone `why` carries the page. Write why the zone is there and why at that place; do not repeat what it contains (text-rules.md, rule 17).
- Give every zone a title a reviewer would use in conversation: "Seat map", not "Zone 3".
- Elements without a `ref` are not listed. Reference what a reviewer would ask about, not every label.
- Keep to a handful of zones. A frame cut into many small zones has no structure left to explain.

## What to check

The loop of verification.md applies; this format adds:

1. Open the PNG of each listed screen.
2. In the file: every zone has a why that states a reason; each listed element opens a note; showing element positions marks the same elements the list names.
