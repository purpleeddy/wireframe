# Wireframe

**Turn a product brief into wireframes your team can click through.**

A skill for Claude Code and Codex. Follow the screen flow, explore edge cases, and see why a control is there. Share the review as one offline HTML file.

**[Try the booking demo](https://purpleeddy.github.io/wireframe/#screen/book)** · [Install for Claude Code](#install-for-claude-code) · [Install for Codex](#install-for-codex)

<a href="https://purpleeddy.github.io/wireframe/#screen/book"><picture><source media="(max-width: 600px)" srcset="docs/booking-hero-mobile.png"><img src="docs/booking-hero.png" alt="Grey phone wireframes of a library seat booking. The reader picks seat 14 on the seat plan and sees it held in a Confirm your seat sheet. If another reader books seat 14 first, a dialog says it is no longer free and offers to hold seat 15."></picture></a>

*Seat 14 is picked and held in a confirm sheet. If another reader books it first, the app [offers seat 15](https://purpleeddy.github.io/wireframe/#screen/seat-gone). The brief calls for a confirmation step. The bottom sheet is a design choice. Sources: [sample brief](docs/service-brief.md) · [review notes](docs/review-notes.md)*

## What you get

- **One offline HTML file.** Readers follow the screens in order, step into edge cases such as a seat taken first, and open the note behind each control.
- **Reasons beside the design.** The file shows which source a screen rests on, what that source says, and why a control looks the way it does. Sources are the pages you name, such as a requirements brief or notes from a site visit. Anything no source covers is marked as a design choice.
- **A pair note for you.** A Markdown file next to the HTML keeps the approved brief, each fact with its source path and lines, and what is still open for review.
- **Measured frames.** The engine measures every frame and reports text that overflows, controls that overlap and touch targets that are too small. Links are checked in a browser pass when a browser is set up, or listed for you to click through by hand.

## Install for Claude Code

**From your project terminal** (macOS or Linux, at the root of your project). Add the skill, then answer the installer's questions:

```sh
npx skills add purpleeddy/wireframe --skill wireframe -a claude-code
```

Then run the first-time setup. It is required once per project:

```sh
WF_SKILL_DIR=.claude/skills/wireframe

# Python 3.9 or later, in a project environment (an existing .venv is kept)
test -d .venv || python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r "$WF_SKILL_DIR/requirements.txt"

# Browser check (Node 20 or later)
(cd "$WF_SKILL_DIR" && npm install && npx playwright-core install chromium)

# Output folders, then the check
mkdir -p wireframes .wireframe-work
python3 -B "$WF_SKILL_DIR/scripts/wireframe.py" doctor

# Sample brief for your first try (an existing file is kept)
cp -n "$WF_SKILL_DIR/evals/fixture/project/evidence/notes/service-brief.md" ./service-brief.md

# Start Claude Code from this same shell, so it uses the same Python
claude
```

`doctor` prints a `fix:` line for anything missing. Next time, start with `. .venv/bin/activate && claude`.

**In Claude Code:**

```text
/wireframe Phone screens for booking a library seat: choose a room, pick a seat, confirm it, and what the reader sees if someone else books the seat first. Evidence: service-brief.md
```

## Install for Codex

**From your project terminal** (macOS or Linux, at the root of your project). Add the skill, then answer the installer's questions:

```sh
npx skills add purpleeddy/wireframe --skill wireframe -a codex
```

Then run the first-time setup. It is required once per project:

```sh
WF_SKILL_DIR=.agents/skills/wireframe

# Python 3.9 or later, in a project environment (an existing .venv is kept)
test -d .venv || python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r "$WF_SKILL_DIR/requirements.txt"

# Browser check (Node 20 or later)
(cd "$WF_SKILL_DIR" && npm install && npx playwright-core install chromium)

# Output folders, then the check
mkdir -p wireframes .wireframe-work
python3 -B "$WF_SKILL_DIR/scripts/wireframe.py" doctor

# Sample brief for your first try (an existing file is kept)
cp -n "$WF_SKILL_DIR/evals/fixture/project/evidence/notes/service-brief.md" ./service-brief.md

# Start Codex from this same shell, so it uses the same Python
codex
```

`doctor` prints a `fix:` line for anything missing. Next time, start with `. .venv/bin/activate && codex`.

**In Codex:**

```text
$wireframe Phone screens for booking a library seat: choose a room, pick a seat, confirm it, and what the reader sees if someone else books the seat first. Evidence: service-brief.md
```

The skill runs only when you call it by name: `/wireframe` in Claude Code, `$wireframe` in Codex.

## Your first wireframe

The [sample brief](docs/service-brief.md) describes an imagined library's seat-booking service. It asks for an explicit confirmation step and leaves the form of that step open.

1. **The agent proposes a brief and waits.** It lists the formats, the canvas, the screens and states it will draw (here the confirm step, and the branch where another reader books the seat first), and which source line backs what. Change anything, then approve.
2. **It builds and checks.** The engine measures every frame. The agent fixes what fails and looks at each screen.
3. **You get two files** in `wireframes/<folder>/`:
   - `<folder>.html`, the document to share
   - `<folder>.md`, the pair note with the brief, the facts with their source lines, and what is left to review

The map below comes from the demo. Each arrow leads from a control to the screen it opens: confirming too late, holding seat 15 instead, then the booking.

[![Map of the seat-taken branch in the demo. From the Confirm your seat sheet for seat 14, an arrow labelled Confirm too late leads to a dialog saying seat 14 is no longer free. Hold seat 15 leads to a new confirm sheet for seat 15, and Confirm booking leads to the booked screen for seat 15.](docs/booking-flow.png)](https://purpleeddy.github.io/wireframe/#wireflow/seat-taken-first)

To change a draft later, name its folder and the change: `/wireframe <folder> move the free-seat count under the room name`.

## Formats

| When you want to review | Format |
|---|---|
| The screens of a product, in use order | `screens` |
| One screen at full size, beside the reason for each zone | `board` |
| One task, step by step through its screens | `walkthrough` |
| One task as a map of arrows from each control to the screen it opens | `wireflow` |
| Every page, tab, sheet, dialog and state as one tree | `sitemap` |
| A classification as a tree, each leaf with its basis | `treemap` |
| The same items as tables with filters | `catalog` |
| A process as lanes, boxes and arrows | `flow` |

All eight formats are experimental. A public web page or a screenshot can also become a new grey draft you can edit. Give the agent the URL or the image.

## More setup

<details>
<summary>Requirements</summary>

- Python 3.9 or later, with Pillow 10.1 or later.
- Node 22.20 or later to run the `skills` installer (version 1.10.0).
- Node 20 or later for the browser check and page capture (Playwright 1.63.0).
- A macOS or Linux shell for the commands above.

</details>

<details>
<summary>Install for every project, or without <code>npx skills</code></summary>

Add `-g` to the `npx skills add` line to install into `~/.claude/skills/wireframe` (Claude Code) or `~/.agents/skills/wireframe` (Codex). Then set `WF_SKILL_DIR` to that path in the setup lines.

Without the installer, clone the repository into the folder your agent reads:

```sh
git clone https://github.com/purpleeddy/wireframe.git .claude/skills/wireframe   # Codex: .agents/skills/wireframe
```

The setup lines stay the same. See [references/setup.md](references/setup.md).

</details>

<details>
<summary>Use your own Chrome, or skip the browser</summary>

`npx playwright-core install chromium` downloads Playwright's Chromium into your user cache. To run an installed Chrome instead, or to work without a browser, set `commands` in the configuration as described in [references/setup.md](references/setup.md#4-browser-commands). Without a browser, documents still build and the agent hands you a short list to check by hand.

</details>

<details>
<summary>Configuration, network and agent sandboxes</summary>

- Settings are optional. They are read from the file named by `WF_BINDING`, then `<skill>/local/wireframe.json`, then `./wireframe.json`. Without one, documents go to `./wireframes` and builds to `./.wireframe-work`. Keys: [references/setup.md](references/setup.md#3-keys).
- Building, checking and publishing never use the network. Only cloning a public page goes online, to an address you agreed to open. Local and private-network addresses are refused. Details: [references/setup.md](references/setup.md#5-network).
- If the browser fails to start inside an agent's sandbox, add `"browser_args": ["--single-process", "--no-sandbox"]` to the configuration. Do this only where that sandbox already confines the process.

</details>

## Licence

Code: MIT ([LICENSE](LICENSE)). Fonts: Pretendard 1.3.9 under the SIL Open Font License 1.1 ([assets/fonts/OFL.txt](assets/fonts/OFL.txt)).
