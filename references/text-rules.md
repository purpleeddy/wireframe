# Text rules

Rules for the words on frames and in notes. Read before writing screen content, element notes or a rules file, and when the build reports one of the checks below.

Every rule names the check that enforces it or is marked *judgement*: a judgement rule is applied by you when you look at the render. Thresholds live in the engine and are printed in each message, so they are not repeated here. Examples use the starter's invented library seat-booking service.

| Check | Level | Rule |
|---|---|---|
| `rationale_in_frame` | warn | 1 |
| `keep_statement` | error | 2 |
| `duplicate_text` | warn | 3 |
| `dot_chain` | warn | 4 |
| `long_text` | warn | 5, 11 |
| `one_word` | error | 8 |
| `forbid` | error | 9 |
| `para_lines` | error | 11 |
| `filler` | error | 12 |
| `purpose_restates_label` | error | 16 |
| `gesture_alternative` | error | 18 |
| `stiff_text` | warn | 19 |

## Where text goes

| Text | Place |
|---|---|
| What a user reads to act | The frame |
| What an element is for, how a value is computed, why a rule exists | `purpose` of the element reference |
| Why a group sits where it does | `why` of the zone |
| What the screen is for | `purpose` of the screen |
| The full wording of a limit | The note of the element it limits |

## On frames

### 1. Show only what a user needs to act and to avoid a wrong conclusion

A frame holds labels, values, glyphs, columns and short lines. Explanation — why a rule exists, how a number is computed, what a control will do, design reasoning — goes to a note, because a reviewer reads frame text as product copy and judges the product by it.

Check: `rationale_in_frame` flags reason words from the locale's lint list. Whether a remaining line is needed is judgement.

- Before, under the seat map: "Seats are released after 15 minutes without check-in because unused bookings kept a third of the room empty."
- After, on the frame: "Check in by 14:15 or the seat is released"
- After, in the element's `purpose`: the reason for the 15-minute rule.

### 2. Keep a limit as one short line beside what it limits

A limit statement stops a wrong conclusion: what a number leaves out, what a state does not promise. Keep it on the frame as one line that starts with its subject, next to the thing it limits, once per frame. The full wording goes to the note. A limit that leaves the frame stays reachable from it — an info mark, a detail line, a sheet — otherwise the trim has deleted it.

Check: the `limit` component is refused without `for`. `keep_statement` fails when the short form is missing from a screen the rules file lists, or the full form from its note.

- Before, a paragraph: "The map shows seats as they were when you opened this page. Someone else may have booked a seat since then, so a seat shown as free can be refused when you confirm."
- After, a limit for the seat map: "Seat map: as of 13:58 · a free seat can be gone at confirm"
- After, in the note: the paragraph.

### 3. Do not restate

Delete a sentence or value that a heading, a column, a cell or a strip on the same frame already gives; when something is said twice, the reader checks whether the two differ. If the sentence was added to rescue a truncated cell, wrap the cell.

Check: `duplicate_text` catches a repeated string. A paraphrase is judgement.

- Before: heading "MY BOOKINGS · 3", then "You have 3 bookings.", then the table.
- After: the heading and the table.

### 4. Label facts instead of chaining them

A dot-separated chain reads well only when every segment is the same kind of thing: an identity, a list of names. When kinds are mixed — place, count, rule, time — the reader cannot tell where one fact ends, so each gets a label (`kv`) or a column.

Check: `dot_chain` flags a long chain. Whether its kinds are mixed is judgement.

- Before: "Reading room B · 2F · 40 seats · 12 free · silent · until 22:00"
- After:

  ```
  Floor    2
  Seats    12 of 40 free
  Rule     Silent
  Closes   22:00
  ```
- Stays a chain: "Reading room B · seat 14" (one identity).

### 5. Compare in rows, not in prose

A sentence that compares two things — this one changed, that one did not — becomes one row per thing with the state in its own column. Aligned rows are compared at a glance; prose has to be parsed.

Check: judgement. `long_text` often points at the sentence.

- Before: "Your booking for today is unchanged; the move applies only to Friday's booking, which is now seat 22."
- After:

  ```
  BOOKING              SEAT   CHANGE
  Today 14:00–16:00    14     Unchanged
  Fri 14:00–16:00      22     Moved from 14
  ```

### 6. Write a summary band as clauses

A band that gives a status and its causes reads: status word, then one clause per cause, each as *subject: value*. A consequence attaches to the clause it comes from, not to the end of the chain, so nobody has to work out what it refers to.

Check: the `band` component takes a label and clauses. The wording of a clause is judgement.

- Before: "You cannot book right now because you already have two bookings and missed one last week, so booking reopens on Monday."
- After: "Booking  **Blocked** · Active bookings: 2 of 2 · Missed check-in: 1, lifted Mon 09:00"

### 7. Split coverage into read and not read

When a block says what a result covers, give it two columns — what was counted and what was not — then at most two labelled rows for conditions that change how to read it, each stated once with its consequence. A reader who sees only the first column must not assume the second is empty.

Check: judgement.

- Before: "Occupancy counts seats with a check-in. Walk-in use and bookings cancelled in the first ten minutes are not counted, so real use is higher than shown."
- After:

  ```
  COUNTED                 NOT COUNTED
  Checked-in bookings     Walk-ins
                          Cancelled within 10 min
  Reading   Real use is higher than shown
  ```

### 8. One word per concept

Choose one word for each thing and each state and use it on every frame and in every note; a second word sends the reader looking for a second thing. A control's label is the same word as the title of what it opens.

Check: `one_word` fails on a synonym the rules file lists as rejected.

- Before: button "Reserve", sheet title "New booking", column "HOLDS".
- After: button "Book seat", sheet title "Book seat", column "BOOKINGS". "Hold" is kept for the unconfirmed 15-minute state only.

### 9. Forbid what must not survive

List strings that must not appear at all: placeholder text, a label retired by a rename, an internal id. A rename is finished when the old word is forbidden and the build is clean, not when the replace ran.

Check: `forbid`.

- Before: "Seat TBD" on one state; "Study hall" on two screens after the rename to "Reading room".
- After: both strings are in the rules file, and the build names the screens that still carry them.

### 10. Hide a count of one

Where one is the normal case, print the count from two up; a column of "1 seat" hides the row that says 3. The blank then means exactly one in every list, and a count that is the point of a label — a tab, a heading — stays.

Check: judgement.

- Before: "Sat 10:00 · 1 seat", "Sun 10:00 · 1 seat", "Mon 10:00 · 3 seats".
- After: "Sat 10:00", "Sun 10:00", "Mon 10:00 · 3 seats". The tab "Bookings (1)" is unchanged.

### 11. A caption is one line

A caption sits directly under the thing it describes. One that needs a second line is a limit (rule 2) or an explanation (rule 1) and goes where those go.

Check: `para_lines` fails when a paragraph exceeds the lines it declares; `long_text` warns earlier.

- Before, two lines under the slot strip: "Each block is 30 minutes. Filled blocks are taken and outlined blocks can be booked by selecting them."
- After: "30 min per block · filled = taken"

### 12. No filler, no instructions for obvious controls

Drop openers, courtesy and hedges, and do not tell a user to press the button they are looking at. Filler makes a mock look finished while saying nothing.

Check: `filler`, against the locale's phrase list. It runs on purposes, zone whys and the `what` of an item too.

- Before: "Please note that you can simply click the button below to confirm your booking."
- After: the button "Confirm booking".

### 13. One grammar per kind of message

Messages of one kind — why a tab is unavailable, empty states, errors — share one pattern, such as *thing: reason*, so the reader learns it once.

Check: judgement.

- Before: "History is unavailable until you make a booking." and "No map — room closed".
- After: "History: no bookings yet" and "Map: room closed today".

### 14. An info mark holds a product fact

Use an info mark for a short fact about the product that a user would ask about at that spot, drawn as an open `popover` state. Design reasoning does not go behind one, and where a shorter label would do, change the label.

Check: judgement.

- Before: an info mark beside "Hold" opening "We chose 15 minutes after comparing three other libraries."
- After: the popover reads "A hold lasts 15 minutes. Confirm to keep the seat."; the comparison goes to the note.

### 15. Simplify toward clearer, never vaguer

After a cut, a first-time reader still has to tell what the item is, what it belongs to, what state it is in and what follows from it. If one of the four is lost, restructure — a column, glyph + word, a group, a precise short phrase — instead of cutting. A specific phrase is not replaced by a generic one, and the subject and the consequence stay.

Check: judgement; the four questions are the test.

- Before: "Closed for exams until 20 June. Bookings after that date are kept."
- Vaguer: "Unavailable"
- Clearer: "Closed for exams · until 20 Jun · later bookings kept"

## In notes

### 16. A purpose does not repeat the label

`purpose` answers what the user gets or decides here; the label already says what the element is, and a reviewer can see that without a note.

Check: `purpose_restates_label`. An item's `what` is held to the same rule against its label.

- Before: label "Book seat", purpose "Button to book the seat."
- After: "Commits the held seat for the chosen slot; the hold timer stops and the seat leaves other readers' maps."

### 17. A note explains; it does not transcribe

Write a note so that it stays true when the frame's numbers change. A note that copies values from the frame is wrong after the next edit of the data.

Check: judgement.

- Before, a zone's `why`: "Shows 12 of 40 seats free in room B."
- After: "The free count sits beside the room name because it decides whether the reader opens the room at all."

## On touch canvases

### 18. Frame text never names a gesture

A frame is the product's screen, and a product does not print "swipe left to cancel" on a row. A gesture lives in three places: the link that declares it (`gesture`), the note of the element that performs it, and the state it reveals — the row pulled aside, the list pulled down. What the reader sees on the frame is that state. If a gesture needs a sentence on the screen to be found, it needs a visible control instead.

Check: `gesture_alternative` fails a swipe or a long press with no plain alternative. Wording that names a gesture is judgement.

- Before, under the list: "Swipe a booking left to cancel it."
- After: a state with the row pulled aside and "Cancel" behind it; "Cancel booking" on the booking's own screen as the alternative.

## In the document's language

### 19. Write notes the way the reviewer talks

Screen and element purposes, zone whys and `own` items are what a reviewer reads in the note, often a person who does not design screens. Write each as one or two short sentences in plain everyday words, the way you would explain it across a table: no design or system jargon, no phrase carried over from another language, no stacked nouns. In a `ko` document every sentence ends in the polite 합니다체 form (`-습니다`, `-ㅂ니다`), never in the plain `-한다` / `-는다` form; an `own` item may instead be a short noun phrase. Say what the reader gets or decides, then the reason, in that order.

Check: `stiff_text` flags a phrase of the locale's `stiff` list (for `ko`: 유지하며, 식별, 에 대한, 을 통해, 것이 가능 and the like) and, for `ko`, a sentence that ends in the plain form. The `en` locale has no list, so an English note is judged by reading it aloud once; so are words any list does not hold.

English (`en`):

- Before, an element `purpose`: "Maintains seat-map context while enabling identification of selectable seats."
- After: "Shows where each free seat is in the room, so the reader can pick one there."
- Before, a zone `why`: "Facilitates booking confirmation decision-making to mitigate user drop-off."
- After: "The booking is confirmed right under the seat and time just picked."
- Before, an `own` item: "Hypothetical design leveraging existing booking-flow layout patterns"
- After: "Follows the layout of an existing page" (the standard item of provenance.md 'Traced from an input')

Korean (`ko`):

- Before, an element `purpose`: "좌석 배치도의 맥락을 유지하며 선택 가능한 좌석을 식별한다."
- After: "열람실 안 위치를 보면서 빈 좌석을 바로 고를 수 있습니다."
- Before, a zone `why`: "예약 확정에 대한 판단을 통해 사용자 이탈을 방지한다."
- After: "고른 좌석과 시간을 확인한 바로 아래에서 예약을 확정하게 했습니다."
- Before, an `own` item: "기존 예약 흐름의 배치를 참고한 가상 설계"
- After: "기존 페이지의 배치를 따름"
