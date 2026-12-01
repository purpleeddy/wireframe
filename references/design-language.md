# Design language

One visual language serves every format. Read this before choosing a component or reaching for the `draw` escape, and when a render looks wrong but the build is clean.

Values live in `assets/tokens.json`. The engine constants and the shell's CSS custom properties are generated from it, so a value is changed there and nowhere else.

## Why monochrome

A grey mock cannot be mistaken for a finished product, so a reviewer argues about structure, wording and flow instead of palette and polish. It also removes the cheapest way to fake hierarchy: with no colour to lean on, every emphasis has to be earned by position, weight or a word, and that order survives into the real design.

## Grey ramp

| Token | Value | Role |
|---|---|---|
| ink | `#1c1c1c` | Primary text; solid fills (primary action, selected segment, selection bar, filled state glyph) |
| line | `#222222` | Strokes that define a thing: frame border, control outlines, table top and head rules, glyph outlines |
| mid | `#4a4a4a` | Secondary text: caps labels, table heads, unselected tabs |
| mute | `#737373` | Tertiary text: captions, sub-lines, keys of key–value rows, placeholders |
| rule | `#9a9a9a` | Dividers between zones and columns |
| dis | `#a6a6a6` | Disabled text and outlines |
| hair | `#d4d4d4` | Row hairlines, quiet group borders |
| sel | `#ececec` | Fill of a selected or highlighted row |
| soft | `#f5f5f5` | Chip fill, blocks in a text-free mock |
| paper | `#ffffff` | Background, control fill |

- mute is the lightest text meant to be read: 4.7:1 on paper. On a `sel` or `soft` fill it falls below 4.5:1 (4.0 on `sel`), so secondary text on those fills is set in mid.
- dis is 2.4:1 on purpose. It carries only what a user cannot act on; a fact they need goes in mute or darker.

## Fixed rules

- Emphasis comes from weight, size, a solid ink fill or an underline. Two weights exist, regular and bold, because a third is not seen at 12px and would need a third measured font file.
- A state is a glyph followed by its word. The `status` component is the only way to draw a state glyph, which makes a bare glyph impossible to author.
- A selected row is a `sel` fill plus a 3px ink bar on its leading edge. The fill alone disappears on a washed-out display and in print; the bar survives both.
- Strokes come in five weights:

| Weight | Use |
|---|---|
| 1 | Hairlines, dividers, quiet outlines, link underline, an arrow that returns |
| 1.2 | Outlines that define a thing: frame border, sheet and popover, buttons, table top rule, most glyph strokes, an arrow that leads onward |
| 1.5 | Marks that have to hold at small size: tick, plus, the attention glyph |
| 2 | Selected-tab underline, the underline of the default choice where choices are text, selected-thumbnail outline, bars in a text-free mock |
| 3 | Selection bar; the paper edge under an arrow |

## Two layers

The drawn frame is the mock; the HTML document is the paper it is shown on. Both use the ramp and the fixed rules. They differ only in the switches below, which follow the layer and not the format.

| Switch | Frame (drawn SVG) | Document (HTML shell) |
|---|---|---|
| Corner radius | 0 | 3px on buttons, inputs and dialogs; 0 elsewhere |
| Base type | 12px | 15px / 1.5 |
| Type scale | 10 · 11 · 12 · 13 · 16 | 12 · 13 · 14 · 15 · 20 · `clamp(22px, 2vw, 30px)` |
| Width | Fixed canvas | Fluid; a table becomes cards under 900px; a tree and a map keep their size, and scroll in a window narrower than they are |
| Text | Measured and placed by coordinates | Browser flow; measured and placed in a tree, on a map and in a diagram |
| Extra | Caption strip above every frame | Print rules |

Square corners keep a frame reading as a drawing. The document's buttons, inputs and dialogs are controls the reader operates, and the 3px radius is what tells them apart from drawn ones.

Frame sizes in this file are those of the `desktop` canvas profile. Another profile sets its own canvas, type scale, heights and glyph size (canvas-profiles.md); the rules stay the same. A phone frame is still this drawing: square corners, the grey ramp, the five strokes.

## Type

Sans stack `Pretendard, "Apple SD Gothic Neo", "Malgun Gothic", Arial, sans-serif`; mono stack `Menlo, Consolas, monospace`. Every SVG text run carries its measured `textLength`, so the geometry holds when the reader's machine substitutes another face.

A substituted face is squeezed or stretched to the measured width, by a few percent: unseen at 12, visible in a 34-unit title. `publish` therefore embeds the two measured faces, cut down to the characters the drawings use, when the config names a command that can cut them (verification.md); whole faces would weigh more than all the frames. Without the command nothing is embedded, and `publish` says so.

| Frame size | Use |
|---|---|
| 10 bold, caps | Section and column labels. Latin only: other scripts have no capitals and are left as written, at 11 bold |
| 11 | Captions, sub-line of a two-line cell, keys, table foot, code |
| 12 | Body, table cells, control labels |
| 13 | Tab labels, an emphasised value |
| 16 bold | Page and sheet titles, key figures |

| Document size | Use |
|---|---|
| 12 | Ids, meta lines, captions |
| 13 | Notes, list rows |
| 14 | Secondary body |
| 15 | Body |
| 20 | Section headings |
| clamp | Page title |

Five steps allow five levels on a frame. When a sixth seems needed, the hierarchy is one level too deep; remove the level (judgement).

## Density (frame layer, `desktop` profile)

| Item | px |
|---|---|
| Canvas | 1200 × 740 |
| Caption strip | 32 |
| Table row: one line / two lines / head | 34 / 40 / 26 |
| Control / small control | 28 / 24 |

- A table row holds two lines at most: a 12px ink line over an 11px mute sub-line. A third line means the row carries detail that belongs in a detail view (judgement).
- Zones are separated by rules and whitespace. A bordered `panel` is for a self-contained summary; boxing every group makes the boxes the loudest thing on the frame (judgement).

## Selection, links, actions

- Selected tab: bold ink, underlined; the others are mid. Selected segment: solid ink with paper text.
- Link: underlined ink text. A hairline underline means "goes somewhere", so nothing else carries one.
- Text choice: where a platform sets the choices of a dialog as text, each is its label in bold ink with no outline, like a text action of a top bar. The default one carries the 2-weight underline of a selected tab: of a set, the one that holds unless the reader picks another. A solid fill there would be the one shape on a line of words, and a regular weight would read as a caption.
- Primary action: one solid ink button per frame or sheet, last in reading order. Other buttons are outlined on paper with a bold label. Two solid buttons leave the reader without a default.
- Chosen item of a set of buttons (`selected`): solid ink, like a selected segment. It marks a choice already made, not an action to take, so it does not count as a second primary button.
- Disabled control: dis text and outline, with its reason beside it in one short line (text-rules.md, rule 13).
- Level: a three-step marker — solid ink, `rule` fill, hollow — followed by its word; only the top step's word is bold. At the end of a list row on a touch canvas no step is bold: the marker already says how high, and a bold word there out-shouts the row's title.
- Dashed stroke: something that is not there — unreached, optional or planned.

If two things on a frame compete for attention, demote one. Adding a third device to settle it is how a mock gets noisy (judgement).

## State

| Meaning | Drawn as |
|---|---|
| Done | Filled disc |
| In progress | Half-filled disc |
| Needs attention | Square with an exclamation stroke |
| Failed | Circle with a cross |
| None | Hollow circle, mute |
| Not applicable | Short dash, mute |

The glyph lets the eye sweep a column; the word says which state without a legend. Either one alone fails a reader: shapes of 9px are easy to confuse, and words do not line up into a pattern.

A state glyph is sized by its word: its radius is three tenths of the type size and never under 4.5. Sized by the glyph box, it would stand taller than a capital on a touch canvas and outweigh the word.

## Sheets and popovers

- A sheet is drawn over the screen that opened it, named by `base`: that screen's spec is rendered again at the `dim` opacity under an ink `wash`. The reader sees where they are and what the sheet covers, and the caller cannot drift from the real screen.
- The wash is set per canvas: 0.05 on `desktop`, 0.18 on a touch canvas. A side sheet has one long edge to hold it. A bottom sheet or a dialog is paper on near-paper under the faint wash, held by its outline alone; under the darker one the surface is the one white thing on the frame.
- On a touch canvas a level edge of the surface slices no line of the caller: a run of text it would cut is left out, with the glyph and marks of that line. Half a line of letters reads as a fault of the drawing.
- Sheet: outlined paper, 16 bold title, close glyph in the top corner, an action row at the bottom with the primary last.
- Popover: a small outlined paper box at its trigger. It covers what is under it without dimming, because the page stays usable around it.
- A static frame has no hover. What a tooltip would say is drawn as an open popover state or moved to a note.

## Phone frames

A phone frame has to read as a phone screen at a glance and still be a drawing. Structure carries that, not imitation:

- System bars are text-free marks in the insets: three short bars and a longer one for the status row, one bar for the home indicator. They say "the system owns this" and nothing else. The status marks stand in the middle of the inset at weight 3: lower and lighter they read as stray hairlines of the app.
- Top bar: back control, bold title, up to two actions. A text action is bold ink without an underline, because the bar already says it acts.
- Tab bar: glyph over label. The selected item is an ink glyph with a bold label; the others are mid. It is never underlined.
- List row: title in ink over a mute line, a trailing value in mute, hair dividers that start at the text. A row that opens something ends in a chevron where the platform draws one. The title is the one line at body size: a state or a level at the end of a row is set a step smaller, like a value there, and never bold.
- Tile: an outlined 48 square at the head of a row, a caps word over a bold figure. It puts the value a reader decides by first and gives the list an edge to read down; greyed when it counts nothing. A tile carries a value of the data, never decoration.
- Chip: a square label, 32 high. A filter that is on is solid ink like a selected segment; one that opens a choice ends in a chevron. A row of chips may run past the edge of the frame, which cuts the last one: the cut is the hint that the row scrolls.
- Segments share the width of their band when every label has room, as both platforms draw them.
- Switch: a square track with a square knob and no outline round the knob; ink track and paper knob when on, paper track and grey knob when off. An outlined knob in an outlined track reads as a check box.
- Text field: outlined in mute at rest, lighter than a button. The focused field then stands out by weight alone.
- Plan: seats as outlined squares on the lines of the room, furniture as `soft` blocks, a window as a double line with its word, a door as a gap. Taken seats are a `sel` fill with a `dis` number, the picked one solid ink, a small ink square marks an extra such as a socket. A room drawn as a plain grid of numbered boxes reads as a keypad.
- Placeholder: a hair box with both diagonals and a caps word, where a picture, a map or a code will be. Nothing is drawn inside that could be reviewed as the picture.
- Bottom sheet: paper over the dimmed caller, a short grabber bar at its top edge. Dialog: a centred outlined panel over the dimmed caller. Its choices are drawn as the platform sets them: buttons, the default one solid and last; or, on `phone-android`, text at the trailing end with the default one underlined and last.
- Toast: a solid ink bar with paper text and an underlined action. It is the one place paper text sits on ink outside a button.
- Keyboard: a `hair` block, paper keys with no outline and no letters; the keys that are not characters are `sel`, and the return key carries its word in bold. Outlined keys on a pale block read as a form of empty fields.
- Focused field: a 2px ink outline and a caret.
- Spacing in a column: 6 between a label and what it names, 20 before the label of the next group, 16 beside a rule, 12 between controls. One gap everywhere groups nothing. A list reaches the edges of its band, so the band adds no padding before its first row or after its last.
- Sheet and dialog: 16 round the content and between its bands.
- Badge: an ink box with paper digits at the corner of its glyph, or a small ink dot.
- Fold on a full-length frame: a dashed mid line with a notch at each edge. Dashed, because it is not a line of the product.
- Placeholder while loading: `soft` and `sel` bars in the shape of the content, never text.

A touch point glyph (a dot in a ring) and an external glyph (a box with an arrow leaving it) exist for notes and maps. Neither is drawn on a product frame to explain a gesture. A dialog that two screens open is drawn over each of them, since the dimmed caller is part of what the frame says.

## Maps

A map shows frames as nodes and the links between them as arrows (format-wireflow.md). Its frames are thumbnails, too small to read, so everything a reader needs to follow the task is drawn at document size around them. Each device below answers one question a reader has, and nothing is added to settle a collision: an arrow that cannot be placed fails the build.

| Device | Drawn as | Why |
|---|---|---|
| Arrow onward | 1.2 ink line, right angles only, a solid head on the target's side | It defines the path, so it takes the stroke that defines a thing |
| Arrow back | 1 mid line with an open head | A return is the lesser path: a lighter line and a hollow head step back, as mute text does |
| Paper edge | 3 paper line under every arrow | The line stays whole across its own frame, and of two lines that cross, one visibly passes over the other |
| Tap mark | 3 ink dot with a paper ring, on the edge of the control that is tapped | It names the control without covering its label. Where a control reaches the frame's side, the mark stands just outside the frame, so it covers nothing of it |
| Gesture mark | The touch point glyph: a dot in a ring | A swipe or a long press has nothing drawn in the frame; the ring says "not a tap", and the label says which |
| Clock | The clock glyph at the frame's side | Nothing is touched: the link happens by itself, so the arrow starts at no control |
| Label | Two lines at most, beside the frame the arrow leaves: the action in bold ink, the condition in mute | The action is the one thing a thumbnail cannot say. A tap and a push add no word, so a swipe or a return is noticed |
| Entry box | Outlined paper box in the first column: kind as a caps label, the wording in ink, where back leads in mute | An entry is not a screen, so it is not drawn as a frame; its wording is product copy and is shown in full |
| Stub | Dashed mid box with the screen's title in ink and its map in mute | Dashed means "not there": the screen is on another map |
| Stack | Hair outline round frames set side by side | The states of one screen read as one place |
| Lane | Hair rule and a caps label | A row of the grid is a line of the task |
| Name | The screen's title under its frame, in ink | A thumbnail's own title is too small to read |
| Caption | The notice at the left and the map's id and title at the right, above the map | A map is copied out of the document like a frame, so it carries its own caption once |

Arrows keep 8 between them and never run through a frame other than the one they leave. Two that run on side by side, along a gutter between columns or a channel between lanes, keep 16: at 8 a pair read as one doubled line. An arrow leaves its frame by the side that faces its target; when another control stands between the touched one and that side, and the touched one is nearer the other side with nothing in that way, it leaves by the other side and goes round, since a line over a control strikes its label out. A label never covers an arrow, a frame or another label. These are checked, not arranged by eye (verification.md).

## Diagrams

A diagram shows a process or a structure as boxes and arrows (format-flow.md). It is drawn on the grid of a map, by the router of a map, at document size. It has one shape, the box, because every further shape is a notation a reader has to learn; what a box is, it says in a word.

| Device | Drawn as | Why |
|---|---|---|
| Box | 160 × 64, paper, 1.2 line: a top row, and a label of two lines at most under it | One size gives every side the same three places for arrows, and a row of boxes one top line |
| Number | Bold digits at the start of the top row, for steps and decisions | The list under the drawing is read against it. Bold digits and not an ink box, so an arrowhead at the corner stays clear |
| Kind | A caps word in the top row: Decision, Store, External, Start, End. A plain step has none | The common case is the quiet one, and a word needs no legend |
| Decision | A small diamond before its word; every way out is a labelled arrow | The mark is found at a glance; the answers stand on the arrows, where the reader follows them |
| Store | A second upright line inside the left edge | A stroke tells it from a step without a new outline |
| Start and end | `sel` fill | Where to begin reading and where it stops are the two things looked for first |
| Not there | Dashed mid outline, or a dashed arrow, with its word: External, Planned, Optional | Dashed means "not there" everywhere in this language; the word says in which way |
| Arrow | As on a map. One that leads to an earlier column is a return: 1 mid with an open head | The main path stays the heavy one |
| Arrow label | The action in bold ink and the condition in mute, where the arrow leaves its box | As on a map. Plain order needs no label, so the labelled arrows are the ones that decide something |
| Fan | Up to three arrows leave a side, 22 apart, each from the part that looks toward its lane | Lines that start toward their target do not cross at the box, and a label fits between two of them |
| Side by side | Two arrows in one gutter or channel run 16 apart, the distance between two ends on a side of a box | A return beside the arrow it answers stays a second line |
| Group | Hair outline round its boxes, a caps title above its top left corner | The quietest line that still closes a shape; it is crossed by arrows and never by a label |
| Lane | Hair rule and a caps title | Who acts, as a row |

Nothing settles a collision here either: an arrow or a label that cannot be placed fails the build, and the fix is in the cells.

## Trees

A tree shows items by level: the root at the left, a column per level, a row per leaf (format-treemap.md). It is drawn at document size from measured widths, like a map, and it is the one drawing a reader folds. Each device answers one question.

| Device | Drawn as | Why |
|---|---|---|
| Label | 14 ink on one line; bold for a branch, regular for a leaf | Weight is the only difference between a group and a fact, so a level needs no size of its own and every column reads at one size |
| Connector | 1 `rule` line, right angles only; the upright part of every branch of a level runs on one track | The labels are the content. The lines only say what hangs under what, so they take the divider grey and not the ink of an arrow |
| Row | A branch stands on the row of its first item; rows are 26 apart, with more room above a branch that follows a sibling, more again for each level under it | Whitespace groups the leaves, so no box or band has to |
| Fold box | 11px outlined paper square after a branch: a minus when unfolded, a plus when folded, at stroke 1.5 | It is the one control inside the drawing, so it is the one outlined shape. Plus and minus are read without a legend |
| Folded count | The number of items a folded branch hides, in mute after its box | A folded branch must not look like a leaf with nothing under it |
| Basis line | 12 mute at the right edge of a leaf's row, under the head "Basis" | Which leaves rest on a source is the first thing asked of a tree of facts; a column answers it for every row at once |
| Row rule | Hair line under the row of each leaf, from its label to the right edge | A leaf and its basis line stand far apart in a wide window. The line makes them one row on screen and on paper; a fill under the pointer would do it on screen only |
| Level names | 12 bold mid above a hair rule | A column means one kind of thing, and the reader is told which |
| Match | `sel` fill with a 3px ink bar on its leading edge | The selected row of a frame, used for the rows a search finds. The label keeps its weight, because a bolder label would no longer fit its measured width |
| Focus | 2px ink outline round the node; a `soft` fill under the pointer | The same outline every focused control of the document has |

An indented tree is the other way to draw a tree: a row per node, each level a step further in (format-sitemap.md). It keeps the label, the fold box, the connector grey and the focus of the tree by level, and differs where a row carries more:

| Device | Drawn as | Why |
|---|---|---|
| Fold box | Before the name of a branch; the connector drops from it and turns to each row under it | The nodes of a branch stand below it, so the line starts where the eye goes down |
| Kind | A word in 12 mute after the name; the name is bold for a page, a tab or a group | A word needs no legend of marks. Weight separates the places a user goes to from what a page shows without leaving it |
| Line under a row | 13 mid on one line, unfolded by its name | What a node is for is read on demand; shown for every node at once it would bury the structure |
| Frame link | Underlined ink at the end of the row, while the line shows | It goes somewhere, and it is the one underline of the drawing |
| No frame | The words "no frame" after the kind | A planned place is in the tree and is not passed off as drawn |

A tree is never scaled to fit: its labels are the page's reading size, and a tree too wide for the page fails the build. A narrower window scrolls it sideways. In a window wider than the tree it takes the width it is given, up to 1440: the spare width goes to the room before the basis lines, so every column and connector stays as measured, and the controls above the tree end at the same edge. In print the fold boxes are dropped and everything is unfolded.

## Tables

A table of the document layer lists items as rows under tabs (format-catalog.md). It is browser text, so nothing in it is measured.

| Device | Drawn as | Why |
|---|---|---|
| Tab | Mid text; the open one bold ink over a 2px ink underline, with its number of rows in mute | The selected tab of a frame and of the document's own navigation |
| Head | 12 bold mid between two `rule` lines | The column label of a frame's table at document size |
| Row | 15 ink label over its group in 12 mute, the fields at 14, the basis line in 13 mute; hair line under each row | Two lines at most, as in a frame's table: what is longer belongs in the detail |
| Unfold mark | A small solid triangle before the label, turned downward when the row is unfolded | A row that opens in place needs a mark that a link does not have; a filled triangle is a shape, not an icon font |
| Unfolded row | `sel` fill and the 3px ink bar; its detail under it, closed by a `rule` line | The bar ties the detail to its row when several rows are open |
| Card | Under 900px each row is a bordered block, every value after its column head in mute | A table narrower than its columns is read by scrolling sideways, and the head is then out of sight |

## Caption strip

Each frame carries a strip above the canvas and outside the frame border: outside, so that it cannot be read as part of the mocked product; on every frame, because frames are copied out of the document one at a time.

- Right side: the screen id and title. Left side, when the project's `data` is `fictional`: a bold notice that the data is invented and the frame is a static wireframe.
- Sizes: the document's caption sizes on every canvas, 10 bold for the notice and 11 for the id. The strip belongs to the paper; at a phone's larger sizes it would fill the width and outweigh the frame under it.
- Narrow canvas: when both do not fit on one line they are stacked at the left, the notice first (wrapped when wider than the canvas), then the id and title.
- Frames the document names itself (in a row, on a walkthrough line, on a map) are shown without the strip, and the document says once that the data is invented.
- Footer of each page: it repeats that names and values are invented and frames static only when the document has strip-less frames, a tall frame in a strip's overlay, or a tree or diagram that prints the notice in its picture. When every frame shown carries its strip, the footer keeps the document date and leaves those two lines out. A `factual` document has no notice on its strips, so its footer always says that the frames are static.

## Glyphs

Vector paths in a 16px box, their strokes spanning about 12px. A touch canvas draws them one and a half times as large, with strokes one weight heavier (1 to 1.2, 1.2 to 1.5, 1.5 to 2): at that size an unchanged stroke is thinner than the stems of the 17-unit text beside it. No sixth weight is added.

- Direction: chevron (four ways), back arrow.
- Marks: tick, cross (close, remove), plus, more, info mark, touch point, external.
- Objects: magnifier, bell, calendar, clock, file, folder, user.
- State and level markers, as above.

A `device` or `thumb` mock holds bars, not words. A miniature with readable text invites review of content nobody wrote.

Add a glyph only where a word alone would not be found at a glance; each new shape is one more thing the reader has to learn (judgement).

## Document layer

- The shell is plain paper around the frames: no fills behind content, sections divided by rules, one sticky bar.
- The element-position toggle overlays numbered markers on a frame: an ink box with paper digits at the element's corner and a dashed outline around it. A hovered or focused element gets a 2px ink outline.
- On a walkthrough step the element that performs the link taken carries a 3px ink outline: the weight of the selection bar, heavier than the hover outline, and nothing is drawn over the frame.
- A frame takes the width it is given and never scrolls sideways: it is one drawing, sharp at any size, and its element positions scale with it. A wide frame is not enlarged past 1.4 of its width.
- A wide frame with zone notes beside it keeps eight tenths of its width at least, since its smallest text falls under 10px below that. In less room the notes go under the frame, which then takes the whole width; only a window narrower than that shrinks it further.
- A tall frame is read at its own size. A page never fits it to the height of the window, and never enlarges it: at six tenths its body text falls to 10px and its labels under 7. It gives up to 0.85 of its size to save a line of a row, and no more; only an overlay, which has to show a frame whole, reduces it to the window, with the same floor. Indexes are exempt and open the full size: gallery cards, map nodes.
- A document of tall frames shows one row per screen: the screen, then its states, views, sheets and dialogs, each once, 16 apart, as few even lines as hold them. A label over each frame names it; no arrows join them, so they read as variants. Zone notes stand beside the first line when it leaves 340 for them, and fold under the row when it does not.
- A walkthrough of tall frames sets its steps in lines, with the move in the gutter between two frames: there the arrows make it a sequence.
- No box is put round a tall frame: its drawn border is its edge.
- A map is shown at its own size and scrolls; it is reduced only in a narrow window. A map and a diagram are the drawings that scroll sideways, because their labels are set at reading size and scaled to fit they would lose them. Frames are links under one drawing of arrows, and the list of arrows below it is folded on screen and unfolded in print.
- The page itself never scrolls sideways. The links of the bar wrap to a second line when they do not fit on one.
- A dialog has a 1px border and a translucent backdrop. One dialog serves the note of an element and the detail of an item; closing it hands the focus back to the node or row that opened it.
- In print the bar, markers and controls are dropped and a frame is not split across pages; a tree is unfolded, an indented tree with every line under its rows, and a catalog prints every tab with every row unfolded.

## What never appears

- Colour — including the customary ones: red for an error, green for success, blue for a link.
- Shadow, gradient or blur. Depth is an outline, and for a sheet the dimmed caller.
- Font icons and emoji, which change shape with the reader's fonts.
- Logos, photographs and illustrations, which pull a review toward brand and taste.
- A device outline, a notch, a platform's typeface or its component styling. They are another company's design, and the insets already carry their effect on layout.
