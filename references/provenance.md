# Provenance

How a document says where each thing comes from. Read before looking for evidence (SKILL.md step 1.3), before writing `refs.json`, `items.json` or `sources.json`, when deciding the basis of an element or an item, and before `publish`.

## Evidence

Only a page of the evidence store (defined in SKILL.md 'Ground rules') backs a claim, because only such a page can be opened again at the same lines to check it. A claim found only in an input, a layout reference, a captured page or a screenshot, the web or memory is not drawn as fact. Suggest adding its source to the evidence store, and let the person choose in the brief: draw now with invented values, or add the source first and come back with the page. Inputs and captured pages may still give layout, structure and wording, all `own` (below, 'Traced from an input').

## Element reference

An element is a component that names a reference. The reference is written once in `refs.json` and its note appears on every screen that draws the element, so two screens cannot describe the same control differently.

```json
"slot_strip": {
  "label": "Time-slot strip",
  "kind": "control",
  "purpose": "Makes the reader choose a slot before a seat, since which seats are free depends on it.",
  "sources": [
    {"id": "branch-visit",
     "supports": "Seats are booked in 30-minute blocks.",
     "limit": "One branch on one day; says nothing about how blocks are shown online."}
  ],
  "own": ["A strip instead of a dropdown", "Taken blocks stay visible"]
}
```

| Field | Holds |
|---|---|
| `label` | The element's name in the notes, the same word the frame uses (text-rules.md, rule 8) |
| `kind` | What sort of thing it is, from the list in spec.md |
| `purpose` | What the element is for, written to text-rules.md, rule 16 |
| `sources` | The sources that back a part of it, each with `supports` and `limit` |
| `convention` | The generic pattern the element follows, when it is one on the list below |
| `own` | The decisions and assumptions that are the designer's |

## Basis

| Basis | Claims | Test |
|---|---|---|
| observed | Someone looked at the real thing and a record of that look exists | Can you point to a capture or a dated note made by looking? |
| documented | Whoever owns the thing describes it in writing | Is there a text by a party who would know? It shows the thing is described, not that it behaves so |
| contract | This project is bound to it: an accepted requirement, an interface definition, a decision of the owner | Would changing it need someone's sign-off? |
| convention | A generic UI pattern on the list below | Is it on the list? If it needs an argument, it is own |
| own | The designer's decision or assumption | Everything else |

- A source has one type — observed, documented or contract — set in `sources.json`. An element's basis is the set of its sources' types, its `convention` if it names one, and own.
- An element with no source is own. Leaving `sources` empty is the honest default, not a gap to fill.
- Position, size and order are own for every element, whatever its sources say: a source can show that a control exists, never that this layout is right. The shell says so once in each note; `own` lists only what is particular to the element.
- observed does not follow from documented. A manual that describes a screen is documented until someone opens the screen.

## Conventions that need no source

Back link · close control · cancel button · sheet header (title and close) · dimmed backdrop behind a sheet · pagination (position, previous, next) · search field.

The list is fixed so that "everyone does it this way" cannot become a general excuse. A pattern outside it is own until a source is attached.

## Traced from an input

A layout reference (inputs.md) is not a source. It shows how someone drew a screen, not that the layout is right or its wording true, so nothing traced from it gets a source row or a `sources.json` entry. Each element that follows it carries one standard `own` item, and wording kept from it is `own` like any other text. An evidence page reached through the input's pair note is a source in the usual way, with its own `supports` and `limit`. A clone (clone.md) is traced the same way; its `data` value follows clone.md section 6.

| Locale | Standard `own` item | Where a part was replaced, for example |
|---|---|---|
| `en` | "Follows the layout of an existing page" | "Logo picture drawn as a grey box" |
| `ko` | "기존 페이지의 배치를 따름" | "로고 그림은 회색 상자로 바꿈" |

A changed block says it is the designer's change instead (clone.md section 8).

## Source rows

```json
"branch-visit": {"title": "Notes from a branch visit, March", "type": "observed",
                 "location": "notes/branch-visit.md", "lines": "12-18"}
```

- `location` is the page's path in the evidence store and `lines` the lines that hold the claim. Older projects that name it `wiki` still build.

- `supports` is one sentence naming the function or pattern the source backs. It is narrower than the element: the example supports the 30-minute block, not the strip.
- `limit` says what the source does not show. Every row has one, because no source shows this design. Usual limits: one place or one date, a description that may lag the thing, another context than this one.
- Attach a source for a claim it supports, not because it is about the same topic. A row that cannot fill `supports` precisely is removed.
- `title` is written for a reader who cannot open the evidence store: what the source is, not its file name.

## Mock formats and fact formats

| | Mock formats | Fact formats |
|---|---|---|
| Formats | `screens`, `board`, `walkthrough`, `wireflow`, `sitemap`, a `flow` in a document whose `data` is `fictional` | `treemap`, `catalog`, a `flow` in a document whose `data` is `factual` |
| Data | Fictional; the caption strip says so on every frame (design-language.md). A clone takes its value by clone.md section 6 | Real |
| Unit of provenance | The element: purpose, sources, own items. A box of a diagram may say what it rests on | The item, and each box and arrow of a diagram: a source row, or an `own` entry that says what is the author's |
| Risk | The mock is read as the product | An unsourced item is read as a fact |

A document has one `data` value. Frames of invented data and a tree of real facts therefore go into two documents: one notice cannot be true of both.

## Items

An item of `items.json` (spec.md, section 16) is a claim, and a reader takes a claim in a tree or a table for a fact. So the default is the other way round from an element: an element with no source is quietly own, an item with no source fails the build (`item_without_basis`) until it says so itself.

| The item is | Write |
|---|---|
| What a source says | A source row. `supports` is the sentence of the source the item rests on, `limit` what the source leaves open |
| What a source says, read further by you | The source row, and an `own` entry that names your part: a number the source does not give, a link between two statements |
| Your grouping, proposal or assumption | An `own` entry that says which of the three it is. "Assumed" and "proposed" are different claims |

- A group is the author's unless a source draws the same line. The page says once that grouping and order are own; the group's `own` entry says it for the item.
- The basis line of an item counts its source rows by type and ends in "Own" when the item has an `own` entry. The tree prints it at the end of every leaf's row and the catalog in its last column, so the share that rests on nothing but the author is in view without opening anything.
- Do not give an item a row so that its line looks better. Three rows that each support a fragment say less than one row and an honest `own` entry.

## Boxes and arrows

A diagram of the `flow` format (format-flow.md) claims two kinds of thing: that a step exists, and that one follows another. Both can be wrong separately, so a box and an arrow each carry their own `sources` and `own`, written as for an item.

- In a document whose `data` is `factual` the build fails on a box or an arrow with neither (`item_without_basis`). The order of steps is seldom in a source: say so with an `own` entry on the arrow instead of leaving the arrow to borrow the standing of its boxes.
- In a document whose `data` is `fictional` a basis is optional. The note of a box still says in words when no source backs it.
- Where a box stands, which lane it is in and how the boxes are grouped are the author's, as position is for an element.

## What ships

| Content | Published HTML | Pair note |
|---|---|---|
| Purpose, zone why, own items, next actions; an item's `what`, `fields` and `own` entries; the `what` and `own` entries of a box or an arrow | Yes | — |
| Source type, title, `supports`, `limit` | Yes | Yes |
| Evidence page (`location`) and `lines` | Removed by `publish` | Yes, from `facts` |
| Input paths and file names, a cloned address or image, the site a note would name | Never | Yes: the input table, the layout-reference line, the clone mark |

The HTML is read by people who cannot open the evidence store or the person's files: a path means nothing to them and exposes how those files are organised. So no note, title or caption names an evidence path, an input file, a cloned address or image, or the cloned site; a frame shows the site's name only where the page's own text does. `publish` and `check --html` screen for the rest (verification.md). The pair note is where the owner goes back to the exact lines to check a claim.

`facts <folder>` prints the pair note's tables as Markdown and writes nothing (the column of evidence pages is headed by the config's `evidence_label`, by default "Location"): one row per source row of every element a frame draws, then the number of elements under each basis, so the share that is own design only is in plain view; then the same two tables for the items the document shows, and for the boxes and arrows of its diagrams.

An element note is shown in this order: its screen and number, purpose, the zone and its why, one basis section, next actions. In the basis section own items come before the source rows, so that the reader meets the designer's decisions first and does not take a source row as backing the whole element. With no sources, one line says in plain words that the whole element, position, size and order included, is own design, and the own items follow; an empty section would look like an omission, and a second section saying the same would be read twice. The detail of an item follows the same order: what it is, its fields, what is the author's own, its source rows, related items.

## Honest status

A document states what was checked and nothing more. In practice:

- Do not attach a source to make an element look grounded. A basis line is a count of sources by type, not a score to raise.
- Do not upgrade a type: a description is not an observation, and a plan is not a contract until it is accepted.
- A source that could not be opened is left out, and the report says which.
- An experimental format is announced as such before work starts (SKILL.md 'Formats').
