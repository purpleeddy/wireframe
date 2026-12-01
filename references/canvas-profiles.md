# Canvas profiles

What a canvas is, what the phone profiles assume, and how a phone screen is written. Read before choosing a canvas, before writing a screen for a phone, and when a touch or path check fails.

A profile lives in `assets/tokens.json` under `canvas`. It sets every size a frame is drawn with, so a spec names no pixel of the device. `"canvas": "<profile>"` in `project.json` sets it for the project; the same field on a screen overrides it; a state, a view, a sheet or a dialog uses the canvas of the screen it derives from or opens over.

## Contents

1. [Profiles](#1-profiles)
2. [The numbers and how far to trust them](#2-the-numbers-and-how-far-to-trust-them)
3. [What a platform changes](#3-what-a-platform-changes)
4. [Type roles](#4-type-roles)
5. [Bands](#5-bands)
6. [Safe area and system bars](#6-safe-area-and-system-bars)
7. [Long screens](#7-long-screens)
8. [Keyboard](#8-keyboard)
9. [Sheets and dialogs](#9-sheets-and-dialogs)
10. [Toasts](#10-toasts)
11. [Navigation](#11-navigation)
12. [Touch rule](#12-touch-rule)
13. [What is not drawn](#13-what-is-not-drawn)
14. [What one platform has and the other lacks](#14-what-one-platform-has-and-the-other-lacks)

## 1. Profiles

| | `desktop` | `phone` | `phone-ios` | `phone-android` |
|---|---|---|---|---|
| Input | pointer | touch | touch | touch |
| Canvas | 1200 × 740 | 390 × 844 | 390 × 844 | 360 × 800 |
| Insets, top / bottom | — | 47 / 34 | 47 / 34 | 24 / 24 |
| Zones | rectangles, or bands | bands | bands | bands |
| Top bar; large title row | — | 54; +52 | 54; +52 | 64; +48 |
| Tab bar | — | 49 | 49 | 64 |
| Minimum touch target | — | 44 | 44 | 48 |
| Type steps | 10 · 11 · 12 · 13 · 16 | 11 · 13 · 15 · 17 · 22 | 11 · 13 · 15 · 17 · 22 | 11 · 12 · 14 · 16 · 22 |
| Control; small control | 28; 24 | 44; 32 | 44; 32 | 44; 32 |
| List or table row, one / two lines | 34 / 40 | 52 / 72 | 52 / 72 | 56 / 72 |
| Glyph box | 16 | 24 | 24 | 24 |
| Zone padding, vertical / side | 12 / 24 | 12 / 16 | 12 / 16 | 12 / 16 |
| Column gaps: plain / after a label / before the next label / beside a rule | 10 throughout | 12 / 6 / 20 / 16 | same | same |
| Padding of a sheet or a dialog | that of a zone | 16, once between bands | same | same |
| Glyph strokes | as written | one weight heavier | same | same |
| Wash over the screen under a sheet or dialog | 0.05 | 0.18 | same | same |
| Keyboard, text / number | — | 336 / 308 | 336 / 308 | 300 / 300 |
| Sheet | right side, 42 % | bottom, as tall as its content, up to 90 % | same | same |
| Dialog width | 420 | 300 | 320 | 312 |
| Choices of a dialog | buttons | buttons | buttons | text at the trailing end |

`phone` is the neutral profile: the geometry of `phone-ios` with no platform's conventions and a dialog width of its own. Use it while the platform is undecided; a design that holds on it carries to either variant. `phone-ios` and `phone-android` extend it and change structural keys only: size, insets, bar heights, type steps, row heights, keyboard, dialog width, minimum touch target. `init --canvas <profile>` starts a project on a profile; a phone profile starts from the phone starter.

Tablets, landscape and folding screens have no profile. A wider screen changes the navigation model (a side rail, list beside detail), not only the size. Record the decision in `project.json` as `"orientation": {"value": "portrait", "why": "…"}`; the document prints the reason.

## 2. The numbers and how far to trust them

Platform sizes move with every system version. A platform profile follows the platform's current guidance on the checked date, 2026-11-21; where an older form still ships, the row says so. Nothing was measured on a device for this skill. Look the rows marked *verify* up again when a project starts, and change `tokens.json` if they have moved: every frame follows.

| Mark | Means |
|---|---|
| confident | Long-standing guidance published by the platform owner |
| checked | Found on the checked date in a named published source that nothing contradicts. "Third party" where the platform owner publishes no figure |
| verify | Recalled, derived, or resting on one source that nothing else confirms: look it up or measure it before a project relies on it |
| own | This skill's choice, not a platform number |

| Number | `phone-ios` | Mark | `phone-android` | Mark |
|---|---|---|---|---|
| Canvas | 390 × 844 | confident: real and common | 360 × 800 | confident: real and common |
| Minimum touch target | 44 | confident | 48 | confident |
| Top inset | 47 | checked, third party; other screen sizes differ | 24 | checked; taller beside a camera cutout |
| Bottom inset | 34 | checked, third party | 24 | checked; 48 with a three-button bar |
| Top bar | 54: a control row of 44 and 10 under it | checked, third party; 44 through system version 18 | 64 | confident |
| Large title row | 52, title at 34 | the row verify: not measured on the current system; the title size confident | 48, title at 28 | checked |
| Tab bar | 49 | checked, third party: with the inset it reserves 83, where the top of the current floating bar sits | 64 | checked; a bar of 80 still ships |
| Body size | 17 | confident | 16 | confident |
| Other type steps | 11 · 13 · 15 · 22 | own: steps picked from the platform's type ramp | 11 · 12 · 14 · 22 | own, likewise |
| List row, one line | 52 | checked, third party | 56 | confident |
| List row, two lines | 72 | verify: derived, with one measurement | 72 | confident |
| Keyboard, text | 336 | checked, third party | 300 | verify: no figure is published; the platform's own keyboard gives about 287 to 311 |
| Keyboard, number | 308 | verify: measured on a 402-wide device | 300 | verify, likewise |
| Dialog width | 320 | verify: one source; 270 through system version 18 | 312 | checked: 360 less 24 on each side, inside the published 280 to 560 |
| Side padding | 16 | checked: the published range is 16 to 20 | 16 | checked |
| Dialog choice as text: padding beside its label | | | 12 | verify: recalled from the platform's text button, not looked up on the checked date |
| Dialog choice as text: between two choices | | | 8 | verify, likewise |
| Dialog choice as text: height | | | 48 | own: the minimum touch target. The platform draws the button lower and gives it this target |
| Sheet, at most 90 % of the height | | own | | own |

Keyboard heights are measured from the bottom edge of the canvas, the bottom inset included. The top bar's back control, title and actions sit in its control row.

## 3. What a platform changes

The engine maps the conventions that change structure. The spec states the fact; the profile decides the drawing.

| Convention | `phone` | `phone-ios` | `phone-android` | Written as |
|---|---|---|---|---|
| Way back in the top bar | Arrow | Chevron and the parent's title; the title is dropped when it does not fit | Arrow | `nav.parent` on the screen |
| Top bar title | Leading | Centred | Leading, at title size | `navbar` |
| Selected tab | Ink glyph, bold label | The same | The same on a `sel` fill | `nav.tab` |
| A row that opens something | Chevron | Chevron | No mark | `"chevron": true` on the row |
| Choices of a dialog | Buttons: two side by side when both labels have room, otherwise stacked | The same | Text on one line at the trailing end, the last choice at the edge; one under another when a line does not hold them | `choices` in a dialog (section 9) |

These stay with the author, because no component decides them:

| Decision | `phone-ios` | `phone-android` |
|---|---|---|
| Primary action | A bottom button, or a bold text action in the top bar | A bottom button |
| Short feedback | No system toast: say why the product has one | A toast with one action is the platform's own |
| Row actions behind a swipe | A platform pattern | Not a platform pattern: prefer a menu or the detail screen. Section 14 says how one spec keeps it for one platform |
| A menu of actions | Opens at the control that asked for it | A bottom sheet |
| Search | At the bottom of the screen in the current design; a field under the title still exists | At the top |

Radii, typefaces, colours, elevation and translucency are never mapped. They change how a screen looks, not what it holds. So `phone-ios` draws its top bar and its tab bar as full-width bands: the current system floats the tab bar as a capsule and gives the top bar no solid background, the bands reserve the same room, and the float is look.

## 4. Type roles

A component asks for a role, and the profile gives the size. A spec that writes `"size": "small"` instead of a number builds on every profile.

| Role | `desktop` | `phone`, `phone-ios` | `phone-android` | Used for |
|---|---|---|---|---|
| `caps` | 10 | 11 | 11 | Caps labels, tab bar labels, badges |
| `small` | 11 | 13 | 12 | Captions, hints, keys, limits, field labels, small controls |
| `sub` | 11 | 15 | 14 | The line under a list row's title, a row's trailing value or state, the keys of a `kv` list, a toast |
| `body` | 12 | 17 | 16 | Body text, control labels, row titles |
| `strong` | 13 | 17 | 16 | Tab labels, an emphasised value. On a phone it is the body size: emphasis is weight alone |
| `title` | 16 | 22 | 22 | Page and sheet titles |

Six roles, five steps per profile. The title of a large top bar is set by the profile and is not a step.

## 5. Bands

On a touch canvas a zone is a band: it spans the width and has no `rect`. Bands stack top to bottom in the order written. A percentage cannot say "a 44-unit bar" on two canvases, nor "taller than the screen", so `rect` on a touch canvas is a `spec` error. `desktop` takes either model, one per screen.

| `h` | The band is |
|---|---|
| `"hug"` (default) | As tall as its content and padding. Empty content gives it no height |
| a number | That tall |
| `"fill"` | The room the other bands leave. A page has exactly one: bands before it are fixed at the top, bands after it at the bottom, and it scrolls when its content is longer |

- A band that holds only a `navbar` or a `tabbar` has no padding. Every other band takes the canvas padding unless `pad` says otherwise.
- A `list` that spans its band draws its rows edge to edge and keeps its text on the padding line. A band that begins with such a list has no padding above it, and one that ends with it none below.
- A column that names no `gap` takes the profile's rhythm (section 1): close after a label, wide before the next one. Write `gap` on a column to set one gap for all of it, as for a title and the line under it.
- `title`, `why`, `edge`, `fill`, `align` and `pad` work as on a rectangle.

```json
"zones": [
  {"key": "bar", "title": "Top bar", "why": "…", "edge": "bottom"},
  {"key": "when", "title": "When", "why": "…", "edge": "bottom"},
  {"key": "map", "h": "fill", "title": "Seat map", "why": "…"},
  {"key": "action", "title": "Your pick", "why": "…", "edge": "top"}
]
```

## 6. Safe area and system bars

An app draws between the insets. The engine draws what the system keeps for itself, text-free: marks of a status row in the top inset and the home bar in the bottom one. A spec never places them.

Text, controls and elements are bounds-checked against the safe area, so anything pushed into an inset is `text_bounds`, `control_bounds` or `element_bounds`. No separate check exists for it.

## 7. Long screens

`"scroll": true` on a screen says its fill band scrolls. Without it, content longer than the band is `zone_overflow`.

A screen that scrolls and is longer than its band gets two renders from one layout:

| Render | Shows | Used |
|---|---|---|
| `<id>` | What the glass shows: the scrolling band cut where the fixed bottom bands begin | Everywhere by default |
| `<id>~full` | The whole length, the fixed bottom bands at the end, and the fold: a dashed line with a notch at each edge where the first screen ends | Behind the "Full length" button of a board; `png` writes both |

- `"scroll": {"to": "<name>"}` on a screen or a state moves the scrolling band up until that node is at its top.
- Elements are numbered once over the whole screen, so a number is the same element on both renders.
- A partly cut row at the fold is the scroll hint. Add no arrow and no words for it.
- A screen with a keyboard or an overlay is one moment: it gets the first render only.
- `primary_below_fold` warns when a primary button sits in the scrolling band below the fold. Put it in a fixed bottom band, or keep it when what stands above has to be read first.

## 8. Keyboard

```json
"keyboard": {"type": "number", "return": "Done"}
```

on a screen or a state, with `"focus": true` on the one field being typed into.

- The keyboard is drawn with keys and no letters. The return key carries its word, because that word is product copy and decides what the key does.
- When the return key leads somewhere, say so: `"keyboard": {"type": "number", "return": "Done", "ref": "card_done", "links": ["Done"]}`. The key is then an element with a note, it performs the link like any control, and an arrow of a map starts on it.
- It reserves its height: bands end above it, a band that holds only a `tabbar` is dropped, and a bottom sheet rests on it. The fill band is cut at the keyboard and moved so the focused field shows.
- The model shows the room that is left. A platform may instead slide the keyboard over the page; what the user can see is the same.
- `keyboard_focus` fails when no field or more than one has the focus, or when the focused field does not show in full above the keyboard.

## 9. Sheets and dialogs

Both are drawn over the dimmed screen named by `base`. One surface is drawn over a page: the base of a sheet or a dialog is a page, a state or a view. A state of a sheet keeps the sheet's base.

| | Sheet on a phone | Dialog |
|---|---|---|
| `mode` | `sheet` | `dialog` |
| Panel | Full width at the bottom edge, a grabber on top | Centred, the profile's dialog width |
| Height | Its bands (`hug` or a number, no `fill`), up to the profile's limit | Its bands |
| Way out | A drawn link back to the base, or a button with `"dismiss": true`. The grabber alone is a gesture | The same |

- Both take 16 of padding round their content and 16 between two bands; a sheet's grabber row stands for most of the padding above its first band. `pad` on a band overrides it.
- A text run of the dimmed screen that the top or bottom edge of the panel would slice is left out, with the marks of its line.
- Every button of a dialog performs a link (`ref` and `links`) or is marked `"dismiss": true`; otherwise `untargeted_choice`. The choice nobody designed is usually the refusal.
- Write the buttons of a dialog as one `choices` node, the choice that loses nothing last and `"primary": true`. The canvas then sets them as its platform does (section 3), so one dialog serves both platforms:

```json
"choices": {"choices": [
  {"button": "Cancel booking", "ref": "cancel_booking", "links": ["Cancel booking"]},
  {"button": "Keep booking", "primary": true, "dismiss": true}
]}
```

- As buttons the `primary` choice is the solid one. As text every choice is its bold label in a box as tall as the minimum touch target, and the `primary` one is underlined: a filled button would be the one shape on a line of words.
- A `row` or a column of buttons in a dialog is drawn as written, on every canvas. Use it only where the platforms must not differ.
- Name dialog buttons by what they do ("Cancel booking", "Keep booking").
- A system permission question cannot be designed. Draw the screen or dialog that explains the request before it, and give both of its answers a target.
- A sheet too tall for its room, or for the room above a keyboard, is `zone_overflow` with both numbers.
- A dialog that two screens open is drawn over each: write it once, and derive the second with `"state_of"` and its own `"base"` (spec.md, section 11). One dialog over one base would show the wrong screen behind it on a map.

## 10. Toasts

```json
"overlay": [{"toast": "Booking cancelled", "action": {"t": "Undo", "ref": "undo_cancel", "links": ["Undo"]}}]
```

on a screen or a state draws an ink bar with paper text above the fixed bottom bands, last of all, without dimming. What it covers can no longer be read or touched. It takes one action at most.

## 11. Navigation

`project.json` holds the tabs once, in bar order:

```json
"app": {"tabs": [
  {"key": "rooms", "label": "Rooms", "icon": "search", "root": "rooms", "ref": "tab_rooms"},
  {"key": "bookings", "label": "Bookings", "icon": "calendar", "root": "bookings", "ref": "tab_bookings"}
]}
```

`"entries"` beside `"tabs"` lists the ways into the app: opened from its icon, from a notification, from a link (spec.md, section 2). Every screen has to be reached from one of them (`unreachable`), and an entry that lands on a screen with nothing under it names the screen that back returns to.

A screen says where it sits: `"nav": {"tab": "rooms", "parent": "rooms"}`. `tab` is the tab it belongs to, `parent` the screen it was pushed from; a root screen has no parent. From these the engine draws:

- the `tabbar`: its items, their order and the selected one. The node carries only badges: `{"tabbar": {"bookings": 3}}`. A count of 0 draws no badge. An item performs every link the screen declares that switches to that tab;
- the back control of the `navbar`, whenever the screen has a parent. Give it a note and its link with `"back": {"ref": …, "links": […]}`.

Two to five tabs. `no_way_back` fails a screen with a parent that has neither a `navbar` nor a drawn link to the parent, and a sheet or a dialog with no way out.

A tab bar is drawn where a band holds one, and nowhere else. Whether a pushed screen keeps the bar is the product's decision; the starter's pushed screens leave it out.

## 12. Touch rule

`touch_target` measures every box a finger acts on: buttons, fields, switches, check boxes, segments, chips, tabs, bar items, rows that open something, and every element that performs a link.

- A box that holds another target is a container and is not measured.
- A smaller box may grow about its centre to the profile's minimum touch target, but only as far as halfway to a neighbour that wants the same room. What is still smaller is an error, with both sizes and the neighbour.
- So a lone 24-unit glyph with room around it passes, and two of them 8 apart fail.
- A text `link` only warns: inline links are exempt in the accessibility guidance this follows.
- In a row that runs past the edge (`"overflow": "scroll"`), a control the edge cuts is not a target until it is scrolled into view, so it is not measured. Put a control that performs a link where it shows in full.
- A chip is 32 high and grows to the minimum touch target like any small target: keep 16 between two rows of chips on `phone-android`, and 16 of padding round a band of them.
- On a touch canvas a check box, a radio and a switch are as tall as a target, label included.
- A choice of a dialog set as text is a box as tall as the minimum touch target and at least as wide, whatever its label measures.

A gesture is not a target. A link performed by a swipe or a long press names the plain way to the same result in `alt`, or the reason there is none in `no_alt` (spec.md, section 9); otherwise `gesture_alternative`.

## 13. What is not drawn

| Left out | Why |
|---|---|
| Device outline, notch, rounded screen corners | They draw another company's product and pull a review toward look. The insets carry their effect on layout |
| Clock, signal and battery | Constant noise that reads as content |
| Platform typefaces | One measuring face keeps every width reproducible |
| Colour, translucency, elevation | The monochrome rules exclude them, and none changes structure |
| A tab bar that floats, a top bar with no background | The bands reserve the room those bars take; how they float is look |
| Letters on keys | The return word is the only key text that is product copy |
| Motion: durations, easing, springs | A link carries how the next screen arrives; motion belongs to a prototype |
| Reach or thumb zones | They depend on hand, grip and device; a check would flag correct designs |
| A floating action button, wheel pickers | Not built. Compose a picker from a bottom sheet with a `list` |

## 14. What one platform has and the other lacks

One spec serves `phone-ios`, `phone-android` and both together when its sizes are roles (section 4), its bars come from the navigation model (section 11) and its dialogs use `choices` (section 9). What only one platform has is marked with `on`, so it can never be missing by accident:

| To say | Write | Effect on another canvas |
|---|---|---|
| A screen exists on one canvas | `"on": "phone-ios"` on the screen | It is not built. Its states follow, and so do the sheets and dialogs over it, unless they name a base of their own |
| A link exists on one canvas | `"on": "phone-ios"` on the link | The link is not declared, and no element performs it |
| A task is walked on one canvas | `"on": "phone-ios"` on the scenario | The scenario is not checked and not shown |

`on` names a canvas profile. It holds in every project: a project on that canvas draws the piece, and a project on any other leaves it out. The build says how many screens it left out and for which canvas, and lists them in `build.json` under `left_out`.

What is left out leaves no gap to explain. An outline passes over it without a word: the cell of a row, a node of the site map, the cell and the edges of a map, an entry that opens it. A column of a map that held nothing else closes. A reference that only a left-out screen draws is not `unused_ref`. Paths are still checked on what remains:

- A link to a left-out screen needs `on` too; without it the link is `bad_target`, and the message names the canvas.
- A scenario that visits a left-out screen or takes a left-out link fails with `scenario_edge` unless the scenario itself is marked. Give the other platform its own way through, as a scenario of its own or as the one both platforms share.
- A screen that only a left-out link reached is `unreachable`.
- A tab's root exists on every canvas: the tabs are one list.

Row actions behind a swipe are the usual case. The swiped state and the dialog it leads to take `"on": "phone-ios"`, and so do the links into them. The other platform keeps the plain way that `alt` already names, here through the detail screen.

### Two platforms in one document

```json
"canvas": ["phone-ios", "phone-android"]
```

in `project.json` draws every screen once on each canvas, in that order.

- A board shows the frames side by side under the canvas names. The notes are shared, and a number names the same element on each frame. In a row, the first cell shows every canvas; the cells after it show the first, and a switch at the head of the row puts them on the other. The gallery, walkthrough steps and maps show the frame of the first canvas.
- A screen marked with `on` is drawn on that canvas alone, and the document marks it with the platform's name.
- Each canvas is checked by itself: geometry, touch targets, references, actions, the ways between screens. A problem met on every canvas is listed once. One met on some names its canvas after the screen: `seats @ phone-android`.
- Scenarios, the rules file and the outlines are checked once, on the first canvas. A scenario marked for a later canvas is left out of the document.
- `png` writes the frame of a later canvas as `<id>@<canvas>.png`, and the contact sheet keeps one group per canvas.
- `canvas` on a screen is a `spec` error here: every screen is drawn on each canvas of the list.

In a project on one canvas, `canvas` on a page means that the page is drawn on another canvas than the project's. That says what it is drawn on, not where it exists, so it is never left out.
