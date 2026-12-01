# Verification

The build–look–fix loop, and what each step lets you claim. Read before the first `build`, when a check fails, and before writing the final report.

## The loop

1. `build` — fix the spec until the error count is zero. Read each warning and either fix it or be able to say why it stands.
2. `png` — open the PNG of every frame you changed, and the contact sheet (`--sheet`) for the set. For a tree, open `treemap.png`; for a site map, `sitemap.png`; for a diagram, `flow-<id>.png`.
3. Fix what you see, then go back to 1. A visual fix can break a measurement.
4. `publish`, then `check --html` on the file. `publish` says in its last line whether the measured faces travel in the file (below).
5. Browser pass, when tooling exists (below).
6. Report.

## Fonts in the file

Frames are measured with one face. A reader who does not have it sees their own, fitted to the measured widths: the geometry holds, the letters are a few percent wide or narrow. When the config names a command under `"commands": {"subset": […]}`, `publish` runs it once for each of the two faces and embeds the result, cut to the characters the frames, maps and diagrams draw.

| In the command | Stands for |
|---|---|
| `{font}` | The file of the face |
| `{text}` | A UTF-8 file of the characters to keep |
| `{out}` | The file to write: the cut face as WOFF2 |

The command is a list of arguments and is run without a shell. If it fails, nothing is published and the exit code is 4. The faces are stored once and written into each drawing as it is shown; `check --html` accepts them as data only, and a face that would be fetched is a leak. Trees and catalogs are browser text and take the reader's face.

## Why measure first

A look at a PNG misses a three-pixel overflow and passes a clipped word, and it cannot be repeated by someone else. A width measured against a box is a number that fails the build. So measurement decides fit and collision, and the eye is kept for what numbers cannot see: hierarchy, balance, emphasis in the wrong place.

Measurement is only as good as its font. Run `doctor` when a build that used to pass starts failing everywhere: a changed font file moves every width.

## What a clean check proves

| Checks | Proves | Does not prove |
|---|---|---|
| `spec` | The spec is well-formed: known components, required fields, declared names | That it says what you meant |
| `text_fit`, `text_bounds`, `para_lines`, `element_bounds`, `control_bounds`, `zone_overflow` | Measured text and boxes stay inside their box, zone and canvas; on a phone, inside the system insets and above the keyboard | That the frame reads well, or that a substituted font looks right: `textLength` holds the width, the glyphs are squeezed to it |
| `text_overlap`, `control_overlap`, `text_crosses_control` | No text or control collides with another | That a rule or a `draw` shape does not run through text; shapes are not measured against text |
| `unknown_ref`, `unknown_source`, `unresolved_world_ref`, `bad_target`, `sheet_without_base`, `duplicate_id` | Every name resolves to exactly one thing | That it is the right thing, or that a note is true |
| `source_row_incomplete` | Every source row says what it supports and where it stops | That the source says so: the engine does not read sources |
| `item_without_basis` | Every item, and in a document of facts every box and arrow of a diagram, has a source row or says what in it is the author's own | That the row backs the whole item, or that an `own` entry is candid |
| `unknown_parent`, `item_cycle`, `unknown_related` | The items form trees with one item on top of each, and every related id is another item | That the grouping is one a reader would expect |
| `tree_depth` | The tree has five levels at most, a site map's indented tree six, and with `text_fit` every label, every line under a row and the whole drawing fit the page at full size | That the tree reads well: open `treemap.png` or `sitemap.png` |
| The nodes of a site map (reported as a spec problem) | Every node names a built screen or says what it is; a screen stands in one node; a state, a sheet, a dialog and a pushed page stand under the screen the screens name | That the top level is what the product's navigation offers |
| `no_match` | Every tab has rows, every column and filter names a field some row has, and every listed filter value fits a row | That a filter is the one a reader needs |
| `unused_ref`, `unplaced_screen`, `unplaced_item`, `sitemap_unplaced` (warn) | — | A reference nobody draws, a screen no outline shows, an item neither the tree nor a tab shows, or a page the site map leaves out, is dead weight or something forgotten; decide which |
| `undrawn_action` | Each declared link is drawn on an element or hidden with a reason | That the reason is sound, or that a user would find the control |
| `non_deterministic_render` | Two renders of the same spec give the same bytes | Correctness: a wrong frame is reproducibly wrong |
| `scenario_edge` | Each step takes a link that its screen declares and draws, and the link leads to the next step | That it is the path a user would take, or that the last screen shows the result |
| `keep_statement` | Each listed short form is on its frames and its full form in its note | That the two say the same thing |
| `forbid`, `one_word` | Listed strings and rejected synonyms are absent from frame texts, note fields, outline and scenario texts, and the texts of items | Anything the rules file does not list |
| `touch_target` | Every box a finger acts on reaches the canvas's minimum target size, or can grow to it without meeting a neighbour | That a thumb reaches it, or that the minimum is still the platform's: the number comes from the profile |
| `keyboard_focus` | A keyboard is up for exactly one field, and that field shows above it | That the keyboard is as tall on a device: its height is an estimate |
| `gesture_alternative`, `untargeted_choice`, `no_way_back` | A swipe or long press has a plain alternative; every dialog button and row action leads somewhere or dismisses; a pushed screen, a sheet and a dialog have a way back; an entry names where back leads | That the alternative is easy to find |
| `unreachable` | Every screen is reached from a declared entry through links that are drawn, or is marked a draft | That the path is one a user would find, or that the entries are all the product has |
| `flow_route` | On every map and every diagram, no arrow runs through a node, along another arrow or under a label, and no label covers anything | That the map or the diagram reads well: open it |
| The boxes and arrows of a diagram (reported as a spec problem) | Every box stands in one cell and has an arrow; no arrow leads into a start or out of an end; a decision has two labelled ways out; a group holds none but its own boxes | That the lanes are the right ones, or that the order is the real one |
| `flow_unplaced`, `flow_wide` (warn) | — | A screen on no map is forgotten or left out on purpose; a lane of more than eight frames is a task to split, a diagram of more than 12 columns a process to split. Decide which |
| `primary_below_fold` (warn) | — | A primary action the first screen does not show is a decision to make: fix it or be able to say why it stands |
| `duplicate_text`, `dot_chain`, `long_text`, `rationale_in_frame`, `stiff_text` (warn), `filler`, `purpose_restates_label` | The patterns in text-rules.md are absent | Clarity; the judgement rules there are still yours. `stiff_text` knows only its locale's list: a note can be clear of it and still hard to read |
| `uneven_panels` (warn) | Every panel of a grid has the same parts in the same order | That the panels say comparable things, or that a row of different panels reads as one set: open the PNG |
| `check --html` | No `file:` URLs, fetching references, secret-looking strings, content outside the expected tags, or matches of the config's `leak_patterns`; every frame matches its hash; every screen, note, source and scenario step the data names is in the file; every item has a basis, and the tree and the tabs show only items of the file; every node of a site map is described and its screen is in the file; every arrow of a diagram joins two of its boxes, and in a document of facts each box and arrow has a basis; size within limits | That the page works when opened |

## Determinism as a tool

The same sources give the same bytes, and no clock time enters an output. That makes a byte diff between two builds a statement about the sources: a frame that changed without a reason is a bug, and a frame that did not change after an edit means the edit did not land where you thought.

## Looking

Open the PNG; do not infer the look from the spec. For each changed frame ask:

- Does one thing lead, or do two compete?
- Does text crowd a rule, or a label float away from its value?
- Is a zone empty or overfull compared with its neighbours?
- On a sheet: is the dimmed caller still recognisable, and does the sheet cover the thing it is about?
- On a phone frame: does it read as a phone screen at a glance (bars, one scrolling area, one action in reach), without imitating a platform's look? Compare its density with a real phone screen, not with a desktop frame.
- On a screen that scrolls: open both renders. Does the first screen show what the screen is for, and does the fold cut through content instead of sitting in a gap that makes the screen look finished?
- On a tree (`treemap.png`): is every label read at once, without its detail? Do the levels mean one kind of thing each, as their names say? Is a branch with a single item under it a level too many? Does the line at the right edge tell which leaves rest on a source?
- On a site map (`sitemap.png`): does the first level name what the product's own navigation offers? Does every name read without the row above it? Would a reader look for a page and not find it?
- On a diagram (`flow-<id>.png`): can each arrow be followed from its box to its head? Does every label sit on its own arrow? Does the main path run left to right in few turns? Is each lane one actor, and each box one thing done?
- On a map (`png --map`): can each arrow be followed from its mark to its head without guessing at a crossing? Does every label sit by its own arrow? Is the main path the straight one? Would a reader miss a screen that the map leaves out?
- Do the text rules marked judgement hold?

Keep a list of the frames you opened. It goes into the report.

## What only a browser shows

- The page: font substitution on the reader's machine; layout at each width, including cards under 900px; no sideways scroll at 1024, 1280 and 1440 wide; sticky bars and scrolling back to place; dialog focus and the order in which Esc closes things; console errors; the back button with hash routes.
- Frames: position markers lining up over a scaled frame; a wide frame scaled to its column, and its notes under it once it would fall below eight tenths of its width; a tall frame fitted to the window height with its notes beside it; the full-length button; the gallery with wide and tall cards.
- Maps and diagrams: a map at each of its three sizes, its frames under the drawing of arrows, and the cut that hides each frame's caption strip; a diagram at each size of a map, with a button exactly over each box.
- Trees: a tree at its own size and scrolled sideways in a narrow window, as wide as a wider window up to its cap with the controls ending where the basis lines end, its rows moving up when a branch folds, the focus outline round the node; a site map with two levels at first, the line under a row unfolding and the rows below moving down, the link at the end of that row.
- Tables: a table at each width, its rows as cards under 900px, the bar on an unfolded row.
- Print: the print layout, with the unfolded list of a map, the whole tree and every tab of a catalog.

The browser pass is a headless run of the published file with the network off. Its command is `commands.shot` of the config (by default `node scripts/shot.mjs` with the `playwright-core` that `npm install` puts in the skill folder and Playwright's own browser; `--playwright <folder>` and `--chrome <program>` in the command are optional and name others; extra Chrome flags come from `browser_args`, setup.md); the engine itself never starts a browser. `shot <folder> [--width 1024,1280,1440] [--hash '#page']` runs that command over the preview and writes a full-page PNG per width and `shot.json` into `shot/` of the work folder. It reports console and script errors, sideways overflow of any page at any width, `#` links that lead nowhere and blocked requests; any of them is exit 1, and no bound command is exit 4. It does not judge the look: open the PNGs.

A DOM emulation shows that links resolve, handlers run and a dialog receives its content. It lays nothing out, so it supports none of the claims above.

When no browser command can run, say so and hand the person a short list to try: the overview at a narrow width, one element note, the overlay with its arrow keys and Esc, the gallery search, print preview, for a phone document one board in a short window and the full-length button, for a map: scroll it, open a frame and come back, follow a stub to its map; for a tree: fold a branch, search, open an item and close it with Esc; for a site map: unfold a branch, select a name, follow its link to the frame and come back; for a diagram: open a box, follow a link in its note to the next box, open the list of arrows; for a catalog: change tab, filter, unfold a row, and narrow the window until the rows are cards.

## Reporting

State, in this order:

- Commands run and the last line of each.
- Errors: zero, or the build is not done. Warnings left, each with its reason.
- Frames opened as PNG, by id; frames built and not opened. Maps, trees and diagrams likewise.
- For a phone document: the canvas, and which of its numbers were looked up again in the platform's guidance (canvas-profiles.md, section 2).
- Browser pass: done with which tool, or not done.
- Formats used that are experimental.

"Verified" is for what was measured or looked at. For the rest, write what happened: "built, not opened", "checked statically, not in a browser".
