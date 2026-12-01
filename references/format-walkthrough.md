# Format: walkthrough

One task followed through its screens, step by step. Read before writing `scenarios.json` or the `walkthrough` outline in `project.json`, and before publishing a document in this format.

## What it is for

A reviewer follows a task from its first screen to its result and judges the path: whether each step is needed, whether the control that leads on can be found, whether the last screen shows the result. Use it beside `screens` when the order of screens is the question. Screens with no task running through them belong in `screens`.

The page shows one scenario at a time, chosen from a picker:

| Part | Shows |
|---|---|
| Summary | Title, goal, what counts as done, and a link to each step |
| Step | A board of the step's screen, headed by the step number and the step's note. The element that performs the link taken is marked on the frame |
| Move | Between two steps: the label of the link taken, the kind of move, and the link's `condition` if it has one |

In a touch document the steps stand in lines, as many to a line as fit at 0.85 of their size or more: three in a full window. Each step is its frame without the caption strip, under its number, title and note. The move stands in the gutter between two frames with an arrow; after the last frame of a line it stands under that frame and points down. Zone notes are left to the single view, which the title of a step opens.

A frame is stored once in the file however many steps show it.

## Scenarios and outline

Scenarios are written in `src/scenarios.json`; spec.md, section 14, gives the fields. The outline picks the ones to show and their order in the picker:

```json
"outline": {
  "walkthrough": {
    "intro": "Two tasks from start to finish.",
    "scenarios": ["book-a-seat", "cancel-a-booking"]
  }
}
```

| Field | Value |
|---|---|
| `intro` | Optional line under the document title |
| `scenarios` | Ids from `scenarios.json`. A scenario left out is still checked, and not shown. One marked `on` for another canvas than the document walks is passed over; a document left with none to show is a `spec` error |

## The move between two steps

The build derives the kind from the two screens; a scenario does not state it.

| Kind | The next step is |
|---|---|
| Stays on the same page | A state or a view of the same screen, or the page under a sheet or dialog that closes |
| Opens a sheet over the page | A sheet |
| Opens a dialog over the page | A dialog |
| Goes to another page | Anything else |

## Writing a scenario

- One task, one result. `goal` says who wants what; `acceptance` names what on the last screen shows that it happened.
- End on a screen that shows the result. When the page looks the same before and after, add a state of it with the changed data (spec.md, section 10) and point the link at that state.
- A step takes a link its screen declares and draws. If the path needs a link no screen declares, the screens are incomplete: add the link there, not a shortcut here.
- Write a `note` when the step needs a line the screen's `purpose` does not give: what the user does or learns here. Without one the purpose is shown.
- Keep one moment of the example data through a scenario (lessons.md, lesson 8). Screens that derive from one world do this by construction; a typed value breaks it.

## What to check

The loop of verification.md applies; this format adds:

1. `scenario_edge` names the scenario, the step and the links that would do.
2. Open the PNG of each screen a scenario ends on: the result has to be visible there.
3. In the file: each scenario reads as one task; the marked element on each frame is the control a user would press; each move names its action; the last frame shows what `acceptance` says.
