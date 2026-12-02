# Wireframe

Turn a product brief into annotated wireframes with Claude Code or Codex. Your team can review them offline in a single HTML file.

A flow map shows how screens connect and where a task branches. Select a control to see what the brief requires and what the designer chose.

**[Try the booking demo](https://purpleeddy.github.io/wireframe/#screen/book)** · [Flow map](https://purpleeddy.github.io/wireframe/#wireflow/seat-taken-first) · [Walkthrough](https://purpleeddy.github.io/wireframe/#walkthrough/seat-taken-first) · [Install](#install) · [Example prompts](#example-prompts)

<a href="https://purpleeddy.github.io/wireframe/#screen/book"><picture><source media="(max-width: 600px)" srcset="docs/booking-hero-mobile.png"><img src="docs/booking-hero.png" alt="Three library app screens showing the seat map, the confirmation for seat 14, and the offer to book seat 15 instead."></picture></a>

In the demo, the app offers seat 15 when someone else books seat 14 before you can confirm.

[Sample brief](docs/service-brief.md) · [Design notes](docs/review-notes.md)

## Install

Run the setup for your agent from the root of your project. The guide includes commands for macOS, Linux, and Windows PowerShell.

**[Set up Claude Code](https://purpleeddy.github.io/wireframe/readme/?agent=claude-code#install)** · **[Set up Codex](https://purpleeddy.github.io/wireframe/readme/?agent=codex#install)**

You’ll need Git, Node.js 22.20 or later, Python 3.9 or later, and your agent’s CLI. On Windows, use Git for Windows. Setup adds the skill to your project, installs its dependencies and Chromium, runs `doctor`, and starts your agent.

<details>
<summary>Just the skill registration command</summary>

**Claude Code**

```sh
npx skills add purpleeddy/wireframe -a claude-code -y
```

**Codex**

```sh
npx skills add purpleeddy/wireframe -a codex -y
```

In Windows PowerShell, use `npx.cmd` in place of `npx`. For installation paths, browser options, and troubleshooting, see the [setup reference](references/setup.md).

</details>

## Example prompts

The examples use `/wireframe` in Claude Code. In Codex, start with `$wireframe`. You can also [copy each prompt for your agent](https://purpleeddy.github.io/wireframe/readme/#examples).

### Start from an idea

```text
/wireframe Sketch a library app that lets me find and book an available seat. If someone books my seat before I confirm, let me choose another one.
```

### Work from a product brief

```text
/wireframe Read service-brief.md and sketch the steps from choosing a seat to confirming the booking. Flag any design choices you make that the brief leaves open.
```

Save the [sample brief](https://purpleeddy.github.io/wireframe/readme/?view=brief) in your project folder, or replace the filename with the path to your own brief.

### Redraw a public web page

```text
/wireframe Open the bookstore below and redraw its homepage as a wireframe. Keep the category list and book grid in their original positions.
https://books.toscrape.com/
```

Your agent proposes the screens and states, then waits for your approval before drawing them.

## Share and revise

Send your team the finished HTML file, such as `designed_wireframe.html`. It opens directly in a browser.

The design notes (`.md`) sit alongside the HTML file. They record the sources and any questions still open for review.

To revise a draft, describe the change to Wireframe in the same project. It updates the screen definitions in `src/` and rebuilds the HTML.

[![Four connected screens showing the path from losing seat 14 to a confirmed booking for seat 15.](docs/booking-flow.png)](https://purpleeddy.github.io/wireframe/#wireflow/seat-taken-first)

[Flow map](https://purpleeddy.github.io/wireframe/#wireflow/seat-taken-first) · See all four screens from the moment seat 14 becomes unavailable to the booking confirmation for seat 15.

[Walkthrough](https://purpleeddy.github.io/wireframe/#walkthrough/seat-taken-first) · Follow the same booking one screen at a time.

The skill also supports site maps, classification trees, filtered tables, and process diagrams. All eight formats are experimental. [Format reference](SKILL.md#formats)

## License

- Code and documentation · [MIT License](LICENSE)
- Pretendard fonts · [SIL Open Font License 1.1](assets/fonts/OFL.txt)
