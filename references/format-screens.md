# Format: screens

A review document for the screens of a product. Read before writing the `screens` outline in `project.json`, and before publishing a document in this format.

## What it is for

A reviewer goes through the product in the order a user would, sees each main screen at full size, and can open the note of any element. It suits a set of screens with states and sheets around a few main pages. For one screen use `board`.

The document has three pages:

| Page | Shows |
|---|---|
| Overview | Numbered groups in use order. Each group has its main screens as large boards, an optional strip of small frames under a board, and a folded list of detail screens |
| All frames | Every frame as a card, with a search box |
| Single view | One frame with its zones and elements listed beside it; reached from any board, cell, card or row, with a link back to where the reader was |

On every frame the reader can show element positions and open an element's note: purpose, zone and its why, own design, sources, next actions. A next action says how it is performed when that is not a tap, and how its target arrives when that is not a plain push.

A project on a touch canvas is a touch document. Its frames are tall and are read at their own size, so its overview has rows in place of boards, strips and folded lists:

| Part | In a touch document |
|---|---|
| Row | One per board of the outline: the screen, then its other frames side by side, each once, each under its label. As few even lines as hold them; a frame gives up to 0.85 of its size to save a line, and no more |
| Frame | Without its caption strip: the label over it names it, and the head of the row says once that the data is invented |
| Zone notes | Beside the first line of the row when it leaves room, else folded under the row |
| Screen that scrolls | A page that leads a row and runs 120 or more past the glass is shown at full length, with its fold mark; any frame 24 or more longer has a "Full length" button on its label |
| All frames | Wider cards, three or four to a line; a card opens the single view |
| Single view | The frame at its own width with its caption strip, zone notes beside it; the page scrolls |

In a project drawn on two canvases (canvas-profiles.md, section 14) a board shows the frame of each canvas side by side under its name, with one set of notes; the first cell of a row does the same, and a switch at its head moves the other cells to the second canvas. The gallery shows the first canvas. A screen that exists on one canvas says so beside its name.

A board, a cell or a detail that names a screen left out for another canvas (`on`) is passed over, so one outline serves each platform.

## Outline

```json
"outline": {
  "screens": {
    "intro": "A reader finds a room, picks a seat, books it and checks the booking later.",
    "groups": [
      {
        "id": "manage",
        "title": "Check a booking",
        "note": "The list of bookings, then one booking with its two tabs.",
        "boards": [
          {"screen": "bookings", "caption": "Three upcoming bookings · the next one first"},
          {"screen": "booking", "caption": "Booking BK-2038 · Wed 13 May",
           "strip": {"label": "The two tabs of a booking",
                     "cells": [{"screen": "booking", "label": "Details", "note": "What was booked"},
                               {"screen": "booking-history", "label": "History", "note": "Every change"}]}}
        ],
        "details": ["bookings-rule"]
      }
    ]
  }
}
```

| Field | Value |
|---|---|
| `intro` | One or two sentences under the document title |
| `groups[].id` | A slug, unique in the outline; it is part of links |
| `groups[].title`, `note` | The group's name and one line about it |
| `groups[].boards[]` | The main screens of the group in use order: `screen`, and a `caption` that names the example shown |
| `boards[].strip` | Optional. `label`, and two or more `cells` of `screen`, `label`, `note`: views of one thing, such as the tabs of a page. A cell opens its frame over the overview, and ← → move along the strip |
| `groups[].details` | Screens that belong to the group but are not on its main path. The document lists them by mode: other states, sheets, other views, other pages |

A touch document writes its boards as rows:

```json
{"screen": "rooms", "caption": "Tue 12 May, 13:58 · every room with its free seats at 14:00",
 "label": "Loaded", "note": "Six rooms on three floors",
 "row": [{"screen": "rooms-loading", "label": "Loading", "note": "Before the list arrives"},
         {"screen": "rooms-search", "label": "Searching", "note": "Two rooms match"}]}
```

| Field | Value |
|---|---|
| `boards[].label`, `note` | Optional. What the first frame of the row is called, and one line about it. Without a label the screen's title is used |
| `boards[].row` | The frames that follow the screen: `screen`, and optional `label` and `note`. A label and a note take one line each over the frame; what is longer is cut there and stays whole in the single view |

`strip` and `details` are refused in a touch document, and `row` in a pointer one: a touch document folds nothing away and shows no frame twice (a second appearance is a `spec` error).

Every id names a screen that builds. A screen left out of the outline still appears under All frames, and the build warns (`unplaced_screen`) unless another format in use shows it.

## Choosing what goes where

- A board is a screen a reviewer must see to follow the product. Keep to the main path; a state or an error belongs in `details`.
- A strip is for views a user switches between in place, and for the states of one screen (loaded, loading, offline, keyboard up). If the frames are steps of a task, they are boards, or a walkthrough.
- In a touch document a row holds one screen with its states, its views, and the sheets and dialogs over it, in the order a user meets them. A dialog may stand in the row of the sheet that leads to it when the story needs it.
- Frames of a row carry no arrows and read as variants of one screen. Steps of a task belong in a walkthrough or on a map.
- A caption says which example the frame shows: who, which item, at what moment. It is what keeps a document of many frames one story.
- Order groups and boards as a user meets them, not as the product's menu lists them.

## Limits

`publish` warns above 120 frames or 4 MB, and refuses a review copy above 300 frames or 15 MB. Split a larger set into several documents.

## What to check

The loop of verification.md applies; this format adds:

1. Open the PNG of each board and the contact sheet (`png --sheet`).
2. In the file: each group reads in use order; every board has a caption; each strip cell opens the right frame and the arrows follow the strip; the note of a sourced element shows what the source supports and its limit; the note of an unsourced one says it is own design.
3. In a touch document: every frame stands in a row at its full size, none twice; no line holds one frame while the line above holds three.
