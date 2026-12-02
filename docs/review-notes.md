# Review notes: library seat booking

This is a phone wireframe for an imagined library app. It covers one task: pick a seat, confirm it, and still leave with a seat when someone else books it first. Every frame, map and walkthrough step in [index.html](index.html) comes from the engine's own build, which finished with 0 errors. Like every format, the document is still experimental.

## What is in the file

- **Overview**: Rooms, Seat plan, Confirm your seat (`#screen/book`), Seat taken first (`#screen/seat-gone`), the retry sheet for seat 15, Booked, and Bookings.
- **Flow maps**: the full path with the conflict lane, plus one line from the lost seat to a booked one ([booking-flow.png](booking-flow.png)).
- **Walkthrough**: "Book a seat" and "Seat taken first", step by step.
- **[booking-hero.png](booking-hero.png)**: crops of three real frames (the seat plan, the confirmation sheet and the conflict dialog) on a plain board. The board is drawn around the frames. Nothing inside them was redrawn. The phone version, [booking-hero-mobile.png](booking-hero-mobile.png), shows the confirmation sheet and the seat-taken dialog at a larger size, and a dashed line marks where part of the sheet is left out.

## What the evidence says

All evidence is the public eval fixture: a made-up library, written for testing.

| Fact used | Fixture line |
|---|---|
| A booking needs an explicit confirmation step, and its form is left open | [service-brief.md L11–12](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/service-brief.md#L11-L12) |
| Rooms, seats and bookings are separate tasks | [service-brief.md L13](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/service-brief.md#L13) |
| The reader signs in with the card number | [service-brief.md L14](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/service-brief.md#L14) |
| A chosen seat is kept for 15 minutes | [service-brief.md L15](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/service-brief.md#L15) |
| Free-seat counts are not live | [service-brief.md L16](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/service-brief.md#L16) |
| Reminders exist and are optional | [service-brief.md L17–18](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/service-brief.md#L17-L18) |
| 30-minute blocks, at most four hours, at most five upcoming bookings | [booking-policy.md L7–11](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/sources/booking-policy.md#L7-L11) |
| Check-in from 15 minutes before; the seat is given up 15 minutes after the start | [booking-policy.md L15–16](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/sources/booking-policy.md#L15-L16) |
| Rooms have a noise rule and a closing time | [booking-policy.md L28–30](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/sources/booking-policy.md#L28-L30) |
| Seats have printed numbers, and readers ask for them by position | [branch-visit.md L13–19](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/branch-visit.md#L13-L19) |

[service-brief.md](service-brief.md) in this folder is a copy of the fixture brief.

## Design choices (not from the evidence)

- **The bottom sheet.** The brief requires a confirmation step but leaves its form open. A sheet keeps the reader on the room's page, so closing it lands back on the plan. The seat is never booked before **Confirm booking**.
- **The seat comes first in the sheet.** The seat number is the largest text, with its table cut from the room plan, because readers think of a spot rather than a number.
- **Hold seat 15.** When the seat is lost, the free seat at the same table is offered, and the reader confirms that seat in the same sheet. Nothing is booked automatically.
- **"See the plan"** closes the dialog onto the plan, where seat 14 is now greyed.
- **The reminder is on by default** and is switched in the sheet. When it fires is not decided.
- **Copy.** Buttons are short verbs, and times appear as plain times with no calendar dates. Sockets, the help desk, the check-in code and all names and numbers are invented.

## Open questions

1. **Can a held seat be lost at all?** The brief says a chosen seat is kept for 15 minutes ([L15](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/service-brief.md#L15)). The "Seat taken first" state therefore assumes another channel can still book the seat, such as a librarian at the desk ([branch-visit.md L19](https://github.com/purpleeddy/wireframe/blob/da1fc33/evals/fixture/project/evidence/notes/branch-visit.md#L19)), or that the hold is not exclusive. This needs a decision before the dialog ships.
2. **Is the sheet the right form?** The step itself is a requirement, but a full page or a dialog would also satisfy the brief.
3. **The table view in the sheet is for reading only.** Its free seats look like controls. Should they be tappable, or drawn more quietly?
4. **Where check-in happens** (the help desk and a code) is assumed. The fixture does not say.

## How it was checked

`doctor` passed, and `build` finished with 0 errors. One warning remains: the Bookings tab root is not on the task map, by choice. `publish` and `check --html` reported 0 leaks and 0 errors. A headless Chrome pass found no console errors, no sideways overflow and no broken links. It covered the overview, `#screen/book`, `#screen/seat-gone` and the flow maps at 860 and 1440 px (`#screen/book` also at 1280 px), and the "Seat taken first" walkthrough at 1440 px only. No font is embedded in the file, so a reader without Pretendard sees their own font, fitted to the measured widths.
