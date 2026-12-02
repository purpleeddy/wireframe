# Spec reference

What the engine accepts in a project's `src/` folder. Read before writing or changing a spec, and when `build` reports a problem: the last section lists every problem kind with its fix.

Specs are JSON data. Nothing in them is executed, and no coordinate is written by hand except through the two escapes in "Leaving the flow".

## Contents

1. [Project folder](#1-project-folder)
2. [project.json](#2-projectjson)
3. [world.json and expressions](#3-worldjson-and-expressions)
4. [refs.json and sources.json](#4-refsjson-and-sourcesjson)
5. [Screens](#5-screens)
6. [Zones](#6-zones)
7. [Layout](#7-layout)
8. [Components](#8-components)
9. [Elements and links](#9-elements-and-links)
10. [States and views](#10-states-and-views)
11. [Sheets and dialogs](#11-sheets-and-dialogs)
12. [Canvas](#12-canvas)
13. [Fragments](#13-fragments)
14. [Scenarios](#14-scenarios)
15. [Rules file](#15-rules-file)
16. [Items](#16-items)
17. [Diagrams](#17-diagrams)
18. [Problems](#18-problems)

## 1. Project folder

```
<folder>/src/
  project.json      title, locale, date, data, formats, outline
  world.json        the one data set every frame reads
  refs.json         element references
  sources.json      what the references cite
  screens/<id>.json one file per screen; the file name is the screen id
  fragments.json    optional: node trees that several screens share
  scenarios.json    optional: tasks as paths through the screens
  rules.json        optional: statements to keep, strings to forbid, one word per concept
  items.json        the items of the fact formats, with what each one rests on
  flows.json        the diagrams of the flow format: lanes, boxes, arrows
```

`init` copies the starter of the formats asked for into this shape: the frame starter, the facts starter (`project.json`, `items.json`, `sources.json`, `rules.json`), the flow starter (`project.json`, `flows.json`, `sources.json`), or several joined when the formats are of several kinds. Its example is rewritten into the approved subject, not replaced by files written from nothing: keep each starter screen that matches one in the brief and rewrite it, and run `drop "<folder>" <id> …` for those the brief does not name. `drop` moves `src/screens/<id>.json` to `dropped/` in the work folder (never over an earlier file there; nothing is deleted) and lists every place in `src/` that still names a moved screen, such as an outline entry, a link `target` or a `state_of`; `build` reports each one as an error until it is rewritten. A screen dropped by mistake is read from `dropped/` and written back with Write. Unlike the rest of the work folder, `dropped/` is kept until the document is final or the person has looked at it: a screen that was not a fresh starter copy (one dropped while editing a draft) has its only copy there, so the pair note's `## Review` and the report name each such file. `init` run again would bring the starter's copy back. `build` reads `src/` and writes frames and `build.json` into the work folder; it never writes into `src/`.

## 2. project.json

| Field | Value |
|---|---|
| `title` | Document title |
| `locale` | `en` or `ko`: the language of the caption strip and the document shell |
| `date` | `YYYY-MM-DD`. The only date in the output; no clock time is read |
| `data` | `fictional` or `factual`, for the whole document. `fictional` adds the notice to every caption strip and to the picture of a tree or a diagram, and the footer repeats it only where some frame is shown without its strip (design-language.md 'Caption strip'). `factual` makes every box and arrow of a diagram say what it rests on |
| `formats` | The formats this document uses, e.g. `["screens", "sitemap"]`. Each one adds its page to the document's one navigation, in this order, and only the scripts and styles of these formats are put into the file |
| `outline` | One entry per format in use; see that format's reference |
| `canvas` | Optional canvas profile for every screen, or a list of two or more to draw every screen once on each; see [Canvas](#12-canvas) |
| `app` | Optional. `{"tabs": […], "entries": […]}`, either or both; see below |
| `orientation` | Optional. `{"value": "portrait", "why": "…"}`: why no other orientation is drawn. The document prints the reason |

`app` is the navigation model of the product:

| Key | Value |
|---|---|
| `tabs` | The tabs in bar order, each `key`, `label`, `icon`, `root` (a screen id) and optional `ref`. Two to five. A `tabbar` draws from it (canvas-profiles.md, section 11) |
| `entries` | The ways into the product, each `key`, `kind`, `target` and optionally `text` and `back` |
| `entries[].kind` | `launch` (the product is opened), `notification` or `link` |
| `entries[].target` | The screen the entry opens |
| `entries[].text` | A notification's wording, or a link's path. `{{…}}` reads the world |
| `entries[].back` | The screen the system's back returns to. Required unless the kind is `launch`: an entry that opens a screen with nothing under it is `no_way_back` |

Entries are where reachability starts: `unreachable` fails a screen that no entry reaches through links that are drawn. A project on a touch canvas declares one entry at least. On a pointer canvas the check runs only once the project declares `entries`; from then on its sheets and dialogs also need a way back. The `wireflow` format draws an entry as a box (format-wireflow.md).

## 3. world.json and expressions

`world.json` holds the data the frames show: one object, any shape. A frame never types a value that exists in the world, and never types a count.

| Form | Meaning |
|---|---|
| `{{path}}` | Look up a dotted path: `{{rooms.1.name}}`. Numbers index lists from 0 |
| `{{count(list, key=value, …)}}` | Number of items in `list` whose fields equal the values. A value that starts with `$` is a path: `count(seats, room=$r.id, taken=false)` |
| `{"each": path, "as": name, "where": {…}, "do": template}` | Inside a list: one copy of `template` per item, with the item bound to `name` (default `it`). `where` keeps the items whose fields equal the given values |

- A string that is exactly one `{{…}}` keeps the value's type, so `"disabled": "{{s.taken}}"` is a flag and `"step": "{{r.level}}"` a number. Inside longer text the value is printed.
- `where` and `count` compare as text: `true`, `false` and numbers match their printed form.
- `each` works wherever a list is expected: children of a stack, table rows, kv pairs, segmented items.
- A path that does not exist is `unresolved_world_ref`.

```json
{"table": ["Room", "Free"],
 "rows": [{"each": "rooms", "as": "r", "do": ["{{r.name}}", "{{count(seats, room=$r.id, taken=false)}}"]}]}
```

## 4. refs.json and sources.json

`refs.json` maps a key to an element reference. A component that carries `"ref": "<key>"` becomes a numbered element whose note shows this entry. provenance.md says how to write one.

| Field | Value |
|---|---|
| `label` | The element's name in notes |
| `kind` | `navigation` (goes to another screen), `action` (changes something), `control` (input or choice that changes what is shown), `data` (information to read), `structure` (a grouping) |
| `purpose` | What the element is for. It must add to the label (`purpose_restates_label`) |
| `sources` | Optional list of `{"id", "supports", "limit"}`. `id` is a key of `sources.json`; both texts are required |
| `convention` | Optional. One of `back-link`, `close`, `cancel`, `sheet-header`, `dimmed-backdrop`, `pagination`, `search-field` |
| `own` | Optional list of the designer's own decisions that are particular to this element |

`sources.json` maps an id to `{"title", "type", "location", "lines"}`. `type` is `observed`, `documented` or `contract`. `location` and `lines` point at a page of the evidence store (`wiki` is read as an older name of `location`); provenance.md 'Source rows' and 'What ships' say how they are written and where they appear.

The basis shown for an element is the types of its sources, then its convention, then own. Position, size and order are always own; the shell says so once in every note.

## 5. Screens

```json
{
  "id": "seats",
  "title": "Seats of a room",
  "mode": "page",
  "purpose": "Pick one seat in a room for one time block and hold it.",
  "zones": [{"key": "header", "rect": [0, 0, 100, 7], "title": "Header", "why": "…", "edge": "bottom", "align": "center"},
            {"key": "map", "rect": [0, 7, 100, 93], "title": "Seat map", "why": "…"}],
  "links": [{"label": "Book seat", "target": "book", "zone": "map", "condition": "A seat is picked"}],
  "content": {
    "header": {"row": [{"title": "{{rooms.1.name}}"}, {"spacer": "fill"}, {"link": "My bookings"}]},
    "map": [{"label": "Seat map"},
            {"button": "Book seat", "primary": true, "ref": "book_seat", "links": ["Book seat"]}]
  }
}
```

| Field | Value |
|---|---|
| `id` | Same as the file name |
| `title` | Shown in the caption strip and the document |
| `mode` | `page`, `view` (another view of a page, such as a tab), `state` (the same page in another state), `sheet` and `dialog` (drawn over another screen) |
| `purpose` | One sentence: what the screen is for |
| `zones` | The areas of the frame; see [Zones](#6-zones) |
| `links` | The actions that lead elsewhere; see [Elements and links](#9-elements-and-links) |
| `content` | Zone key → a node, or a list of nodes (a list is a column) |
| `hide` | `{"<link label>": "<reason>"}` for a declared link this screen does not draw |
| `world` | `{"<path>": value}` overrides of the world for this screen |
| `base` | Sheets and dialogs only: the screen it opens over |
| `canvas` | Optional canvas profile for a page of a project on one canvas; see [Canvas](#12-canvas) |
| `on` | Optional: the one canvas the screen exists on. A project on another canvas leaves it out, with its states and what opens over it; see [Canvas](#12-canvas) |
| `nav` | `{"tab", "parent"}`: the tab the screen belongs to and the screen it was pushed from. A `navbar` draws its way back from `parent` |
| `scroll` | `true`: the fill band scrolls. `{"to": "<name>"}`: it is moved up to that node |
| `keyboard` | `{"type": "text" or "number", "return": "<word>"}`: the keyboard is up; one field carries `"focus": true`. `ref` and `links` make the return key an element that performs those links. Touch canvases only |
| `overlay` | `[{"toast": "<text>", "action": {"t", "ref", "links"}}]`: drawn over the page, last |
| `draft` | `"<reason>"`: the screen is not wired in yet. `unreachable` passes over it and its states, and the document prints the reason |

`scroll`, `keyboard` and `overlay` say what one moment of the screen adds, so a state may set them too. canvas-profiles.md, sections 7 to 10, says how each is drawn.

A screen with `state_of` takes other fields; see [States and views](#10-states-and-views).

## 6. Zones

A zone is an area of the frame with a reason. A screen uses one of two models for all its zones:

- **Rectangles.** `rect` is `[x, y, w, h]` in percent of the canvas (of the sheet panel for a sheet). Pointer canvases only.
- **Bands.** No `rect`: the zone spans the width, and the zones stack top to bottom. `h` is `"hug"` (default), a number, or `"fill"` for the one band of a page that takes the room left over. Required on a touch canvas and in a dialog; canvas-profiles.md, section 5.

| Field | Value |
|---|---|
| `key` | Unique within the screen; `content` and `links` refer to it |
| `rect` | Percent; `x + w` and `y + h` stay within 100 |
| `h` | Bands only: `"hug"`, `"fill"` or a number |
| `title`, `why` | The zone's name and why it sits there. Both appear in notes, never on the frame |
| `edge` | A rule on a side: `top`, `bottom`, `left`, `right`, or a list of them |
| `fill` | `soft` or `sel` |
| `pad` | A number or `[vertical, horizontal]`. The default is the canvas margin |
| `align` | Where the content sits vertically: `top` (default), `center`, `bottom` |

Content taller than the zone is `zone_overflow`. The fill band of a screen with `"scroll": true` is the exception: it scrolls.

## 7. Layout

A node is an object whose **first key** names its stack or component; the keys after it are properties. `{"button": "Save", "primary": true}` is a button; `{"primary": true, "button": "Save"}` is an error.

### Stacks

| Stack | Children | Properties |
|---|---|---|
| `row` | Left to right | `gap`, `align`: `baseline` (default; first text baselines line up), `top`, `center`, `bottom`; `overflow`: `"scroll"` for a row that runs past the edge of the frame, which cuts it (touch canvases: canvas-profiles.md, section 12) |
| `col` | Top to bottom | `gap` (one gap throughout; without it the profile's rhythm: canvas-profiles.md, section 5), `align`: `start` (default), `center`, `end` |
| `grid` | Equal cells, `columns` to a line | `columns` (required), `gap` |
| `panel` | A column with padding and an outline | `title` (caps label), `pad`, `gap`, `h`, `edge`: `box` (default) or `none`, `fill`: `soft` or `sel` |
| `choices` | The buttons of a dialog, the one that loses nothing last and `primary` | None. The canvas sets them as its platform does: buttons, or text at the trailing end (canvas-profiles.md, sections 3 and 9). In a dialog only |

Panels side by side in a row share one height.

Sibling panels that present one set — the cells of a `grid`, a row of summary cards — keep one structure: the same components in the same order, so the row reads as one kind of thing compared across. Where one panel has no value, show a dash or a zero in the same component; where one panel has no action, give none of them a control and reach the target from elsewhere, or give each its own. A panel built differently reads as a different thing or as a gap. When evening panels out, move content that no longer fits elsewhere (the screen header, another zone) rather than deleting it, and list what moved or was dropped in the report to the person. `uneven_panels` warns on a grid; a row of panels with different jobs (a list beside a form) is not a set and is judgement.

- Before: four cards in a grid, three of them a count and a link, the fourth a count and a line of text.
- After: four cards, each a count and a link; or each a count and a line of text, with the links in one row under the grid.

### Width

Every node takes `w`:

| `w` | Result |
|---|---|
| a number | That many frame units |
| `"40%"` | A share of the stack's width |
| `"fill"` | In a row: an equal share of what is left. In a column: the full width |
| `"hug"` | As wide as the content |

Without `w`, stacks and `para`, `band`, `textarea`, `tabs`, `table`, `code`, `tree`, `list`, `skeleton`, `navbar`, `tabbar`, `pull` fill; every other component hugs. Content wider than its row or column is `zone_overflow`, with both numbers.

### Spacer and rule

- `{"spacer": 16}` is a fixed gap along the stack. `{"spacer": "fill"}` takes all spare room: it pushes what follows to the far end of a row, or to the bottom of a zone or of a panel with `h`.
- `{"rule": "hair"}` draws a line across a column or down a row. Tones: `hair`, `rule`, `line`.

### Leaving the flow

- `"at": [x, y]` on any node places it at that offset inside its zone, outside the stack. Use it for illustrations; overlap with other content is reported.
- `{"popover": […], "anchor": "<name>"}` hangs a small panel under the node of that name and covers what is beneath. Properties: `w`, `side`: `start` (default) or `end`, `pad`, `gap`.
- `{"draw": […], "w": …, "h": …}` draws primitives in a box of that size: `rect` `[x, y, w, h]`, `line` `[x1, y1, x2, y2]`, `circle` `[cx, cy, r]`, `path` (points, with `closed`) and `text` with `xy`. Each takes `fill`, `stroke` or `tone` as a grey name, `sw` as a stroke weight and `dash`. A dashed stroke means "not there".

## 8. Components

Common properties: `w`, `at`, `name` (so a patch, a `limit` or a popover can refer to the node), `ref` and `links` (see [Elements and links](#9-elements-and-links)).

A `size` is a step of the canvas's type scale, or a role name (`caps`, `small`, `sub`, `body`, `strong`, `title`), which keeps a spec independent of the canvas. Tones are `ink`, `mid`, `mute`, `dis`.

| Component | Value | Properties |
|---|---|---|
| `title` | Text | — (page or sheet title) |
| `text` | Text | `size`, `bold`, `tone`, `mono`; with `w`: `align` (`start`, `middle`, `end`), `trunc` |
| `label` | Text | — (caps label of a section) |
| `para` | Text, wrapped | `size`, `bold`, `tone`, `lines` (most lines allowed, default 3) |
| `limit` | One line | `for` (required): the `name` of the node it limits |
| `link` | Text | `size`, `bold`, `disabled`, `arrow`, `icon` |
| `band` | Label | `value`, `clauses` (list): a summary line |
| `button` | Label | `primary` (the one action to take), `selected` (the chosen one of a set, drawn solid like a selected segment), `disabled`, `small`, `icon`, `dismiss` (it only closes the sheet or dialog it is on) |
| `field` | Value | `label`, `placeholder`, `hint`, `disabled`, `mono`, `icon`: `search`, `select`, `date`; `focus` (heavier outline and a caret) |
| `textarea` | Text | `label`, `placeholder`, `rows` (default 3), `focus` |
| `checkbox`, `radio` | Label | `on`, `disabled` |
| `toggle` | Label | `on`, `disabled`: a switch at the far end of its label |
| `tabs` | List of labels or `{"t", "ref", "links", "disabled"}` | `selected`: a label, or a position from 0 |
| `segmented` | List of labels | `selected`, `disabled` (list), `cell` (minimum cell width), `label` (a caption over it, as a field has). On a touch canvas the cells share the width on offer; `"w": "hug"` keeps them as wide as their labels |
| `chip` | Label | `removable`; `selected` (a filter that is on), `menu` (it opens a choice: a chevron after the label), `disabled` |
| `status` | Word | `glyph` (required): `done`, `progress`, `attention`, `failed`, `none`, `na`; `bold`, `tone`, `size` |
| `level` | Word | `step` (required): 1, 2 or 3; `size` |
| `icon` | Name | `tone`, `badge` (a count, or `true` for a dot) |
| `table` | Columns | `rows`, `row` (row height), `selected`, `disabled` (row positions), `foot`, `elements` |
| `kv` | List of `[key, value]` | `key_w`, `line` |
| `code` | List of lines | `first` (first line number), `highlight` (line numbers), `marks` (`{"<line>": "tag"}`) |
| `tree` | List of `[depth, kind, label]`; kind is `open`, `closed`, `leaf` | `selected` (a label), `icons` |
| `device` | `list`, `form`, `profile`, `pass` | `h`: a phone outline with bars, never text |
| `thumb` | `plain`, `selected`, `dashed` | `h`: a small screen node |
| `list` | List of rows | `selected` (row positions), `swiped`: `{"row": r, "actions": [{"t", "ref", "links", "dismiss"}]}` |
| `skeleton` | `list` or `text` | `count`: bars where content will be, never text; `lead`: `tile`, `thumb` or `glyph`, what stands at the head of the rows to come |
| `plan` | List of rows | `walls`, `legend`: a floor plan to pick a place from (below) |
| `media` | Word, or `""` | `h`, `ratio` (width to height, 1 unless given): a crossed box where a picture, a map or a code will be |
| `navbar` | Title | `back`: `{"ref", "links"}`, `actions` (at most two of `{"icon" or "t", "ref", "links", "badge", "disabled"}`), `large`. Touch canvases only |
| `tabbar` | `{"<tab key>": badge}` | — (items come from `app.tabs`, the selected one from `nav.tab`). Touch canvases only |
| `pull` | Word | — (the row shown while a list is pulled down to refresh). Touch canvases only |

Icons: `back`, `bell`, `calendar`, `check`, `chevron-down`, `chevron-left`, `chevron-right`, `chevron-up`, `clock`, `close`, `external`, `file`, `folder`, `info`, `more`, `plus`, `search`, `touch`, `user`.

A state is drawn with `status`, never with a bare `icon`.

### Tables

A column is a head text, or `{"head", "w", "align"}`: `w` is a number or `"fill"` (leave it out to hug the content), `align` is `start` or `end`. A row is a list of cells. A cell is:

- text;
- `{"t": "first line", "b": "second line"}` with optional `bold`, `mono`, `tone`, `trunc`;
- a leaf component: `{"link": "Open", "arrow": true}`, `{"status": …}`, `{"button": …, "small": true}`.

`kv` values take the same three forms. Text too wide for a fixed column is `text_fit`; set `trunc` to cut it with an ellipsis instead.

### Lists

A row of a `list` is an object:

| Key | Value |
|---|---|
| `t`, `b` | Title, and an optional line under it. `trunc` cuts a title that is too long |
| `lead` | A glyph name, `"thumb"` for a soft square, or a tile: `{"tile": "12", "caps": "free", "disabled": false}`, an outlined square with a caps word over the figure the reader decides by. Use it on rows of two lines |
| `trail` | Text, or a leaf component such as `status`, `level` or `toggle`, at the far end. On a touch canvas a `status` or a `level` there is set at the `sub` size unless it names one |
| `chevron` | `true`: the row opens something. The canvas decides whether a chevron is drawn |
| `ref`, `links` | The row is an element and performs those links |
| `disabled` | Greyed |

`each` generates rows like any list. A patch cannot name a generated row, so `selected` and `swiped` on the list address rows by position from 0. A swiped row is drawn pulled aside with its actions behind it; each action performs a link or is marked `"dismiss": true`.

### Plans

A `plan` draws a room to pick a place in. Its value is a list of rows from the far wall to the near one; a row is a list of cells, or `null` for an aisle.

```json
{"plan": [
   [{"each": "seats", "where": {"line": 1}, "as": "s", "do": {"seat": "{{s.seat}}", "taken": "{{s.taken}}", "picked": "{{s.picked}}", "mark": "{{s.socket}}"}}],
   [{"block": "A", "span": 4}],
   null,
   [{"seat": "5"}, {"seat": "6", "taken": true}, null, {"seat": "7", "picked": true}]
 ],
 "walls": {"top": "Window", "bottom": {"door": "Entrance", "at": "end"}},
 "legend": {"free": "Free", "taken": "Taken", "picked": "Your pick", "mark": "Socket"}}
```

| Cell | Drawn as |
|---|---|
| `{"seat": "<name>"}` | An outlined square with its name; a target. `taken`: grey, no target. `picked`: solid ink. `mark`: a small square in its corner, for an extra such as a socket |
| `{"block": "<word>", "span": n}` | Furniture across `n` cells: a `soft` bar with its word, or none for `""` |
| `null` | A gap one cell wide |

- `walls` draws the outline of the room. `top` and `bottom` take a word, drawn as a window (a double line that carries the word), or `{"door": "<word>", "at": "start" | "middle" | "end"}`, a gap with the word outside it.
- `legend` gives the word for each state to explain, in the order free, taken, picked, mark; leave a state out when the plan does not use it. The words are product copy, so the spec writes them.
- A seat is a control height tall and a third wider. Give the plan `"w"` to set its width; centre it with a `col` that has `"align": "center"`.
- The plan as a whole takes `ref`. Seats come from the world with `each`, so a count beside the plan and the plan itself cannot disagree.

## 9. Elements and links

- A node with `ref` is an element. Elements are numbered in reading order, and the document shows a note for each.
- `"links": ["<label>"]` on an element says it performs those declared links. Every link a screen declares is performed by an element, or listed under `hide` with the reason; otherwise `undrawn_action`.
- Tab items, list rows, row actions, navbar actions, a toast's action and a keyboard's return key take `ref` and `links` of their own.
- Parts of a table become elements through `elements`: `{"ref", "links", "row": r}`, `{"col": c}` or `{"cell": [r, c]}`, counted from 0. A column includes its head.

A link takes these keys and no others:

| Key | Value |
|---|---|
| `label`, `target` | The action's name, unique on the screen, and the screen it leads to |
| `zone`, `condition` | Optional: the zone it belongs to, and when it applies |
| `gesture` | `tap` (default), `long-press`, `swipe-left`, `swipe-right`, `swipe-up`, `swipe-down`, or `auto` for something that happens by itself: a timer, a change on the server. An `auto` link needs no element. The others need a touch canvas |
| `alt` | For a swipe or a long press: the label of a link that reaches the same result with a tap, written `"<screen>/<label>"` when it is on another screen. Without it, `gesture_alternative` |
| `no_alt` | The reason there is no alternative, in place of `alt` |
| `transition` | Write only `replace` (no way back) or `external` (leaves the app; the target is the screen shown on return). Everything else is derived |
| `on` | The one canvas the link exists on. A project on another canvas does not declare it, and no element performs it there |

The build adds to every link how its target arrives, and the document shows it in the element's note:

| Transition | Derived when |
|---|---|
| `none` | The target is the same screen, or a state or view of it |
| `modal` | The target is a sheet or a dialog |
| `back` | The target is a screen this one lies over: the one it was pushed from or opens over, or one further down |
| `tab` | The target is the root of another tab |
| `push` | Anything else |

Frame text never names a gesture (text-rules.md, rule 18): a gesture shows in the note, and as the state it reveals.

## 10. States and views

A screen with `state_of` is drawn from another screen plus changes, so the two cannot drift apart. Its mode is `state` or `view`.

| Field | Value |
|---|---|
| `id`, `title`, `mode`, `purpose` | Its own |
| `state_of` | The screen it derives from |
| `world` | Overrides of the world: often the whole difference |
| `patch` | A list of operations on the base screen's content |
| `hide` | Links the base declares and this state does not draw. `null` in place of a reason draws again a link the base hides |
| `base` | Only for a sheet or a dialog drawn again over another screen; see [Sheets and dialogs](#11-sheets-and-dialogs) |
| `scroll`, `keyboard`, `overlay` | As on a full screen; see [Screens](#5-screens) |

| Operation | Effect |
|---|---|
| `{"set": "<name>", "props": {…}}` | Merge properties into the named node; `null` removes one |
| `{"replace": "<name>", "with": node}` | Put another node in its place |
| `{"remove": "<name>"}` | Take it out |
| `{"after": "<name>", "add": node}`, `{"before": …}` | Insert one node or a list beside it |
| `{"zone": "<key>", "content": …}` | Replace the whole content of a zone |

Zones and links come from the base screen.

```json
{"id": "seats-full", "title": "Seats of a room · block full", "mode": "state", "state_of": "seats",
 "purpose": "Show that a time block has no free seat.",
 "world": {"view.slot": "16:00"},
 "hide": {"Book seat": "No seat is free in this block."},
 "patch": [{"set": "book_button", "props": {"disabled": true, "primary": null}}]}
```

## 11. Sheets and dialogs

A sheet has `"mode": "sheet"` and `"base": "<screen id>"`; a dialog has `"mode": "dialog"` and a base. The base is rendered again, dimmed, with the `world` overrides of what opens over it. A state of a sheet or a dialog is drawn over the same base; what a base may be is in canvas-profiles.md section 9.

- On `desktop` a sheet is a panel at the right side. Its zone rects are percent of that panel, not of the frame.
- On a phone a sheet rises from the bottom edge and is as tall as its bands.
- A dialog is a centred panel as tall as its bands, on every canvas. Each of its buttons performs a link or is marked `"dismiss": true`; otherwise `untargeted_choice`. Write them as one `choices` node, and the canvas sets them as its platform does.

The same sheet or dialog over another screen is a derived screen that names its own base:

```json
{"id": "booking-cancel-ask", "title": "Cancel booking? · from Booking", "mode": "dialog",
 "state_of": "cancel-ask", "base": "booking", "purpose": "Ask the same question over the screen it was asked from."}
```

It takes its zones, content and links from `state_of`, its `mode` is that sheet's or dialog's, and it is a place of its own: a link has to lead to it, and its way back is to its own base. Use it when one question is asked from two screens, so that each caller shows under its own copy.

Give a sheet a header zone (title and a close icon), a body, and an action zone at the bottom with the primary button last. canvas-profiles.md, section 9, has the phone rules.

## 12. Canvas

A canvas profile in `assets/tokens.json` sets the frame's width and height, the caption strip, the zone padding, the type scale, control and row heights, glyph size, and where a sheet's panel sits. `desktop` is the default: 1200 × 740, type scale 10 · 11 · 12 · 13 · 16. `phone`, `phone-ios` and `phone-android` are touch canvases with system insets, bands and their own components.

How `"canvas"` is set for a project, a screen and what derives from it: canvas-profiles.md, opening section.

`"canvas": ["<profile>", "<profile>"]` draws every screen once on each canvas and shows the frames side by side. Problems of one canvas name it after the screen: `seats @ phone-android`. `canvas` on a screen is an error there.

`"on": "<profile>"` on a screen, a link or a scenario says that it exists on that canvas alone. A project on that canvas has it; a project on any other leaves it out, and its outlines pass over the gap. So one spec builds for each platform and for both. canvas-profiles.md, section 14, has the rules.

canvas-profiles.md is the reference for the profiles and for everything a touch canvas adds.

## 13. Fragments

`fragments.json` maps a name to a node, or a list of nodes, that several screens share.

```json
{
  "back": [
    {"link": "{{label}}", "icon": "back", "ref": "{{ref}}", "links": ["{{label}}"]},
    {"rule": "hair"}
  ]
}
```

`{"use": "back", "with": {"label": "Rooms", "ref": "back_rooms"}}` stands for those nodes: inside a list it is replaced by them, and as the content of a zone it is that content.

- `with` binds names for the fragment's expressions. Its values are evaluated where the fragment is used, so `"with": {"s": "{{s}}"}` hands an `each` item on.
- A fragment reads the world and its bindings, and nothing else of the screen that uses it. A name it reads that neither provides is a `spec` error naming the fragment and the name.
- Fragments do not nest, and a `use` object takes only `use` and `with`.
- A patch reaches the nodes a screen writes itself, not the nodes inside a fragment. A state that needs another header replaces the zone.

## 14. Scenarios

`scenarios.json` maps an id to one task as a path through the screens. The `walkthrough` format shows scenarios (format-walkthrough.md); they are checked whether or not that format is in use.

```json
{
  "book-a-seat": {
    "title": "Book a seat",
    "goal": "A reader who wants to study this afternoon ends with a confirmed seat.",
    "acceptance": "The new booking is first in My bookings, with the time to check in by.",
    "steps": [
      {"screen": "rooms", "link": "Open room", "note": "The reader compares rooms by free seats and opens one."},
      {"screen": "seats", "link": "Book seat"},
      {"screen": "book", "link": "Confirm booking"},
      {"screen": "bookings-booked"}
    ]
  }
}
```

| Field | Value |
|---|---|
| The key | The scenario id: lower-case letters, digits and hyphens. It is part of links |
| `title`, `goal`, `acceptance` | The task's name, what the user wants, and what shows that it is done |
| `steps` | Two or more, in order |
| `steps[].screen` | A screen id |
| `steps[].link` | The label of the link taken to the next step. Every step but the last has one |
| `steps[].note` | Optional line about the step |
| `on` | Optional: the one canvas the task is walked on. A project on another canvas neither checks nor shows the scenario |

`scenario_edge` fails a step whose `link` its screen does not declare, hides under `hide`, or points at another screen than the next step. The message lists the labels that would do. It also fails a step whose screen or link exists on another canvas only, unless the scenario is marked `on` for that canvas: a path with a gap is no path.

## 15. Rules file

`rules.json` holds three lists. text-rules.md says when to write each (rules 2, 8 and 9).

```json
{
  "keep": [
    {"short": "or the seat is released", "screens": ["seats", "book", "booking"],
     "full": "a booking with no check-in by the end of its window is released", "ref": "check_in"},
    {"short": "a seat can be gone at confirm", "screens": ["rooms"],
     "full": "a seat counted as free can be taken before the reader confirms", "zone": "rooms/list"}
  ],
  "forbid": ["TBD", "Study hall"],
  "one_word": [{"word": "book", "not": ["reserve", "reservation"]}]
}
```

| List | Entry | Problem |
|---|---|---|
| `keep` | `short`: wording a frame draws. `screens`: the frames that draw it. `full`: wording its note holds. Then where that note is: `ref` (a key of `refs.json`, for its `purpose`) or `zone` (`"<screen>/<zone key>"`, for its `why`) | `keep_statement` when a listed frame has no text run that contains `short`, when the note does not contain `full`, or when the note cannot be opened from a listed frame: the frame does not draw the `ref`, or the zone belongs to another screen |
| `forbid` | A string that must not appear | `forbid` wherever it appears |
| `one_word` | `word`, and under `not` the synonyms rejected for it | `one_word` wherever a synonym appears |

- `forbid` and `one_word` read every text a frame draws, the screen title in its caption strip included; the notes: a reference's `label`, `purpose`, `own` items and source rows (`supports`, `limit`), a zone's `title` and `why`, a screen's `purpose`, a link's `label` and `condition`; and the document title, the outline's texts and the scenarios' texts.
- Matching ignores case and runs of whitespace. An ASCII phrase matches whole words only, so list each form to catch (`reserve`, `reserved`); a phrase in another script matches anywhere.

## 16. Items

`items.json` holds what the fact formats show: `treemap` draws the items as a tree, `catalog` lists them as rows (format-treemap.md, format-catalog.md). It maps an id to an item. A project of fact formats alone needs no screen, no `world.json` and no `refs.json`.

```json
{
  "holds": {
    "label": "Holds",
    "parent": "booking",
    "what": "What happens between picking a seat and confirming the booking.",
    "own": ["The grouping"]
  },
  "hold-15": {
    "label": "A picked seat is held for 15 minutes",
    "parent": "holds",
    "what": "While the hold runs, the seat is shown as taken to every other reader.",
    "fields": {"Applies to": "Every reader", "Status": "In force"},
    "sources": [
      {"id": "service-brief", "supports": "A seat chosen online is kept for 15 minutes before it must be confirmed.",
       "limit": "The brief sets the length, not what the reader is shown while it runs."}
    ],
    "related": ["hold-one"]
  }
}
```

| Field | Value |
|---|---|
| The key | The item's id: lower-case letters, digits and hyphens. It is part of links, so it stays when the label changes |
| `label` | The name a reader sees, on one line. The tree holds a label up to 300px wide at its type size, about 45 Latin letters or 25 Hangul syllables |
| `what` | One or two sentences that say what the item is. It must add to the label (`purpose_restates_label`) |
| `parent` | The id of the item it stands under. The item without one is a top; the order of the file is the order of the tree |
| `fields` | Optional. A map of names to short values. A name is shown as written: it is a column head of the catalog and a line of the detail |
| `sources` | Rows of `{"id", "supports", "limit"}`, as in `refs.json`; `id` is a key of `sources.json` |
| `own` | A list of what in the item is the author's: a grouping, a reading of a source, an assumption |
| `related` | Ids of other items a reader may want next |

- An item is read as a fact. Each one therefore has a source row, or an `own` entry that says what is the author's; with neither it is `item_without_basis`. An item may have both. provenance.md says how to choose.
- A group is an item too. Its basis is usually one `own` entry, because the grouping is the author's.
- The parents form the tree. A parent that is no item is `unknown_parent`, an item above itself is `item_cycle`, and an id written twice is `duplicate_id`. What stands under such an item is passed over without a message of its own.
- `forbid` and `one_word` of the rules file read every text of every item.

## 17. Diagrams

`flows.json` maps an id to a diagram of the `flow` format. format-flow.md gives every field, what is drawn and how to write one; this is the shape. A project of `flow` alone needs no screen, no `world.json` and no `refs.json`.

```json
{
  "book-a-seat": {
    "title": "Booking a seat",
    "lanes": [{"title": "Reader", "cells": ["pick", null, "confirm"]},
              {"title": "Service", "cells": [null, "hold", null, "still", "book"]}],
    "nodes": {"pick": {"label": "Picks a free seat"},
              "hold": {"label": "Holds the seat for 15 minutes", "what": "The seat shows as taken to every other reader.", "own": ["Assumed"]},
              "confirm": {"label": "Confirms with the library card"},
              "still": {"kind": "decision", "label": "Seat still held?"},
              "book": {"kind": "end", "label": "Records the booking"}},
    "edges": [["pick", "hold"], ["hold", "confirm"], ["confirm", "still"], ["still", "book", "Yes"],
              {"from": "still", "to": "pick", "label": "No", "condition": "The hold ran out", "own": ["Proposed"]}]
  }
}
```

| Part | Value |
|---|---|
| `title`, `intro`, `numbered` | The name, an optional line, and `false` when the boxes are not steps |
| `lanes` | Rows of the grid: `title` and `cells`, each `null` or a node id. Every node stands in one cell |
| `nodes` | id → `label` (two lines of a box at most), `kind` (`step`, `decision`, `store`, `external`, `start`, `end`), `status` (`planned`, `optional`), `what`, `sources`, `own` |
| `edges` | `["<from>", "<to>", "<label>", "<condition>"]` with the last two optional, or an object that adds `status`, `sources` and `own` |
| `groups` | `title` and `nodes`: boxes in one block of cells, outlined together |

- No box stands alone, no arrow leads into a `start` or out of an `end`, and a `decision` has two labelled ways out at least; otherwise `spec`.
- With `"data": "factual"` a box or an arrow without a source row and without an `own` entry is `item_without_basis`. Source rows are checked as for an item.
- `forbid` and `one_word` of the rules file read every text of every diagram.
- The outline is `"flow": {"intro": …, "diagrams": ["<id>", …]}`. Without `diagrams` every diagram of the file is shown, in the order written.

## 18. Problems

`build` prints one line per problem: level, kind, screen, the node or text, the measured numbers, then the fix. Errors fail the build; warnings are read and either fixed or justified. A screen that stops on a `spec` error is reported once: the states, sheets and dialogs built on it are passed over without a message of their own.

| Kind | Level | Raised when | Fix |
|---|---|---|---|
| `spec` | error | A file, field, component or property is not what this reference describes | Follow the message: it names the path and what is accepted there |
| `text_fit` | error | A text is wider than the room it must fit; a label of a tree or a site map is wider than 300px, or the drawing is wider than the 1224px a page holds; the label of a box of a diagram needs more than two lines, or the title of a group is wider than a box | Shorten it, widen its container, or set `trunc` on a table cell; shorten the labels of the level, or the line of the node, that the message names |
| `text_bounds` | error | A text leaves the drawable area: the frame inside its system insets, or the panel of a sheet or dialog | Move the component inside its zone or shorten the text |
| `para_lines` | error | A paragraph needs more lines than `lines`, or a textarea more than `rows` | Shorten it or raise the limit |
| `element_bounds` | error | An element's box leaves the drawable area | Keep the component that carries the `ref` inside |
| `control_bounds` | error | A control or popover leaves the drawable area | Move or narrow it; for a popover set `side` or anchor it higher |
| `text_overlap` | error | Two texts overlap | Give them separate rows or more width |
| `control_overlap` | error | Two controls overlap | Separate them with a gap or another row |
| `text_crosses_control` | error | A text runs into a control it is not part of | Move the text clear |
| `zone_overflow` | error | Content is wider or taller than its row, column, panel, table or zone; fixed bands leave the fill band no room; a sheet or dialog is taller than its room | Remove or shorten content, enlarge the zone, or set `scroll` on a screen whose fill band scrolls |
| `unknown_ref` | error | A `ref` is not a key of `refs.json` | Add the entry or correct the key |
| `unused_ref` | warn | No component carries a reference, on a screen that is built or on one left out for another canvas | Use it or remove it |
| `unknown_source` | error | A reference, an item, or a box or an arrow of a diagram cites an id that `sources.json` does not have | Add the source or correct the id |
| `source_row_incomplete` | error | A source row of a reference, of an item, or of a box or an arrow of a diagram lacks `supports` or `limit` | Say what the source supports and what it does not show |
| `unresolved_world_ref` | error | An expression or a world override names a path that does not exist | Add the path to `world.json` or correct the expression |
| `bad_target` | error | A link's `target` is not a screen; or the target exists on another canvas only and the link has no `on` | Point it at an existing screen id; limit the link with `on`, or draw the target on this canvas too |
| `sheet_without_base` | error | The `base` of a sheet or a dialog is missing or not a screen | Set `base` to the screen it opens over |
| `duplicate_id` | error | Two screen files declare the same `id`; `items.json` writes an id twice | Give every screen and every item its own id |
| `unknown_parent` | error | An item's `parent` is not an item | Name the id of the item it stands under, or leave `parent` out for the top |
| `item_cycle` | error | An item is its own ancestor | Take one `parent` out of the ring the message spells out |
| `item_without_basis` | error | An item has no source row and no `own` entry; in a document whose `data` is `factual`, the same for a box or an arrow of a diagram | Cite a source with what it supports and its limit, or say under `own` what is the author's |
| `unknown_related` | error | `related` names an id that is not another item | Correct the id or take the entry out |
| `no_match` | error | A tab of the catalog holds no row; a column or a filter names a field no row has; a listed filter value fits no row, or a row has a value the list leaves out | Name what the rows have, or take the entry out |
| `tree_depth` | error | The tree has more than five levels, or a site map more than six | Take a level out, or draw the deepest branch as a tree of its own (`root`); leave the deepest nodes of a site map to the frames |
| `undrawn_action` | error | A declared link is neither performed by an element nor hidden with a reason | Add the label to an element's `links`, or to `hide` |
| `non_deterministic_render` | error | Two renders of the same sources differ | Report it; a spec cannot cause this |
| `scenario_edge` | error | A scenario step names a screen that does not exist, or a link that its screen does not declare, hides, or points elsewhere than the next step; or a screen or a link that exists on another canvas only, in a scenario not marked for it | Take one of the links the message lists, or change the step; mark the scenario `on` when the task belongs to one canvas |
| `keep_statement` | error | A frame lacks the short form the rules file lists for it, or the note lacks the full form | Put the statement back, or correct the rule |
| `forbid` | error | A frame text, a note field, an outline or scenario text, or a text of an item contains a forbidden string | Remove the string |
| `one_word` | error | A frame text, a note field, an outline or scenario text, or a text of an item uses a rejected synonym | Write the preferred word |
| `touch_target` | error | On a touch canvas, a box a finger acts on cannot reach the canvas's minimum target size without meeting a neighbour. A text link only warns | Enlarge it, or move the neighbour away |
| `keyboard_focus` | error | A screen with a keyboard has no focused field, more than one, or one that does not show in full above the keyboard | Set `focus` on the one field being typed into; move it up |
| `gesture_alternative` | error | A link performed by a swipe or a long press names no link that does the same with a tap | Add `alt`, or `no_alt` with the reason |
| `untargeted_choice` | error | A button of a dialog, or an action behind a swiped row, performs no link and is not marked `dismiss` | Give it `ref` and `links`, or `"dismiss": true` |
| `no_way_back` | error | A screen with `nav.parent` has no navbar and no drawn link to the parent; a sheet or dialog has no drawn link to its base and no `dismiss` button (on a touch canvas, and on a pointer canvas once `app.entries` is declared); an entry other than a launch names no `back` | Draw a navbar, a close or a cancel control; set `back` on the entry |
| `unreachable` | error | No entry reaches a screen through links that are drawn. A screen with its states and views counts as one place. A touch project that declares no entry gets one line for the project | Declare and draw a link to it, list it under `app.entries`, or mark it `draft` with the reason |
| `flow_route` | error | An arrow or a label of a map or a diagram cannot be placed without touching another arrow, a label or a node; an entry's text does not fit its box | Follow the message: it names what is in the way. format-wireflow.md and format-flow.md list the usual causes |
| `flow_unplaced` | warn | The `wireflow` format is in use and some screens are on no map; one line gives the count and the first ids | Place them in a cell, or leave them when no map is meant to hold them |
| `flow_wide` | warn | A lane of a map holds more than eight cells of frames; a diagram has more than 12 columns | Split the task into two maps, the process into two diagrams |
| `sitemap_unplaced` | warn | The `sitemap` format is in use and some built pages stand in no node; one line gives the count and the first ids | Give each a node, or leave it when the site map is not meant to hold it |
| `primary_below_fold` | warn | A primary button of a scrolling band lies below the first screen | Move it into a fixed bottom band, or keep it when the content above has to be read first |
| `unplaced_screen` | warn | No outline of a format in use shows some screens; one line gives the count and the first ids | Place them in an outline, or remove the screens |
| `unplaced_item` | warn | A fact format is in use and some items are neither under the root of the tree nor under a tab; one line gives the count and the first ids | Place them, or take them out of `items.json` |
| `duplicate_text` | warn | The same sentence is drawn twice on a frame | State it once |
| `dot_chain` | warn | One text joins a long chain of clauses with dots | Split it into columns, a `kv` or a `band` |
| `long_text` | warn | A line or paragraph is longer than a reader takes in at a glance | Cut it to what the reader needs; move the rest to a note |
| `rationale_in_frame` | warn | Frame text explains a reason | Move the reason to the zone's `why` or the reference's `purpose` |
| `filler` | error | Frame text, a `purpose`, a `why`, or the `what` of an item or of a box contains a filler phrase | Delete the phrase |
| `purpose_restates_label` | error | A `purpose`, or the `what` of an item or of a box, adds next to nothing to its `label` | Say what the element is for, what the item is, or what happens in the box |
| `stiff_text` | warn | A screen's or a reference's `purpose`, a zone's `why`, an `own` entry, or the `what` of an item or of a box holds a phrase of the locale's `stiff` list, or a sentence in it ends in the plain form instead of the polite one. English has no list | Rewrite it as text-rules.md, rule 19 says |
| `uneven_panels` | warn | The panels of one `grid` are not built from the same components in the same order (spacers aside) | Give every panel the same parts: a dash for a missing value, the same control on each or on none |
