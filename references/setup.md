# Setup

Use the [setup guide](https://purpleeddy.github.io/wireframe/readme/#install) to add Wireframe to a project. This reference covers install locations, configuration, and the checks that run before Wireframe draws a screen.

## Contents

1. [Install](#1-install)
2. [Configuration](#2-configuration)
3. [Keys](#3-keys)
4. [Browser commands](#4-browser-commands)
5. [Network](#5-network)
6. [Fonts](#6-fonts)
7. [Doctor](#7-doctor)

## 1. Install

The project setup requires Git, Node.js 22.20 or later for `npx skills`, Python 3.9 or later, and either Claude Code or the Codex CLI. On native Windows, use PowerShell and Git for Windows. In WSL, select the Linux commands. See [Playwright’s system requirements](https://playwright.dev/docs/intro#system-requirements) for supported browser platforms.

Run the commands for your agent in the project root. The installer registers the skill. The remaining commands create or reuse `.venv`, install Pillow 10.1 or later and the pinned version of `playwright-core`, download Chromium, create the output directories, and run `doctor` before starting your agent.

- [Set up Claude Code](https://purpleeddy.github.io/wireframe/readme/?agent=claude-code#install)
- [Set up Codex](https://purpleeddy.github.io/wireframe/readme/?agent=codex#install)

| Agent | This project | All projects | Invoke with |
|---|---|---|---|
| Claude Code | `.claude/skills/wireframe/` | `~/.claude/skills/wireframe/` | `/wireframe` |
| Codex | `.agents/skills/wireframe/` | `~/.agents/skills/wireframe/` | `$wireframe` |

Codex also reads `~/.codex/skills/wireframe/`. To register the skill for all projects, add `-g` to the registration command and use the corresponding global skill path in the setup commands. Keep the Python environment and output directories in the project you are working on.

For a manual install, clone the repository into the project’s skill directory from the table above, then run the dependency and environment steps in the setup guide. Invoke Wireframe by name in your agent’s session.

### Starting another session

Start your agent from the same project environment so it can find Pillow. On macOS or Linux, run `. .venv/bin/activate && claude` or `. .venv/bin/activate && codex`. In Windows PowerShell, run `cmd.exe /d /c 'call .venv\Scripts\activate.bat && claude'` or substitute `codex` for `claude`.

If Windows recognizes `py -3 --version` but cannot find `python`, change `Invoke-Step python -m venv .venv` in the setup commands to `Invoke-Step py -3 -m venv .venv`.

## 2. Configuration

Wireframe uses the first configuration file it finds, in this order.

1. The JSON file named by the `WF_BINDING` environment variable.
2. `local/wireframe.json` in the skill directory.
3. `wireframe.json` in the project root.
4. Built-in defaults if none of these files exists.

Relative paths in a configuration file resolve against its directory. Without a configuration file, review documents go in `./wireframes` and build artifacts in `./.wireframe-work`. The setup commands create both directories. Unknown keys and invalid value types stop the command and identify the offending key.

For installation-specific settings, use `local/wireframe.json`. Put additional instructions for the agent in `local/adapter.md`. Both files are excluded from version control.

## 3. Keys

All keys are optional.

| Key | Default | Purpose |
|---|---|---|
| `output_root` | `./wireframes` | Holds one directory per document, with the review HTML, design notes, and `src/`. |
| `work_root` | `./.wireframe-work` | Holds builds, PNGs, previews, browser reports, and captures. A project’s `dropped/` directory can contain source screens removed from a draft. Review those before cleaning up. |
| `fonts_dir` | `<skill>/assets/fonts` | Directory containing the two pinned font files. |
| `commands` | `shot` and `capture` | Maps command names to argument lists. Wireframe runs each command without a shell. See [Browser commands](#4-browser-commands). |
| `deny_names` | Unset | Regular expression for blocked project names or path components. Names beginning with `.` or `_` are already restricted. |
| `leak_patterns` | `[]` | Additional regular expressions for `publish` and `check --html`. Accepts a pattern or an object with `name` and `pattern` fields. Built-in checks still apply. |
| `browser_args` | `[]` | Extra Chromium flags for `shot` and `capture`. Each flag must begin with `--`. |
| `capture_locale` | Project locale, otherwise `en-US` | Language requested when capturing a page. Override with `capture --locale`. |
| `require_proxy` | `false` | Requires `HTTPS_PROXY` or `HTTP_PROXY` for captures. |
| `evidence_label` | `Location` | Heading for the source-location column in tables printed by `facts`. |

Source records use `location` for the evidence page. Older records using `wiki` are also accepted.

For example, to place review documents under `docs/wireframes` and customize the heading used for sources, add this to `wireframe.json`.

```json
{
  "output_root": "docs/wireframes",
  "work_root": ".wireframe-work",
  "evidence_label": "Source"
}
```

## 4. Browser commands

`shot` opens a generated file and checks its screens and links. `capture` opens an approved public URL and records the page for a new wireframe. Both load `playwright-core` from the skill directory and launch Playwright’s Chromium by default.

```json
{
  "commands": {
    "shot": ["node", "{script}", "--html", "{html}", "--out", "{out}", "--widths", "{widths}", "--hash", "{hash}"],
    "capture": ["node", "{script}", "--url", "{url}", "--out", "{out}"]
  }
}
```

A custom `commands` object replaces the default set. Include every command you intend to use. Placeholders such as `{script}`, `{html}`, `{out}`, `{url}`, `{widths}`, and `{hash}` must occupy an entire argument. An argument beginning with `{skill}/` resolves against the skill directory. An optional font-subsetting command can use `{font}`, `{text}`, and `{out}`.

To use a different Playwright installation, pass `--playwright <directory>`. To use an installed Chrome executable, add `--chrome` and its full path to each browser command. For example, if Chromium reports `No usable sandbox!` on Ubuntu 24.04, use the path printed by `command -v google-chrome`. If it prints `/usr/bin/google-chrome`, use the following configuration.

```json
{
  "commands": {
    "shot": ["node", "{script}", "--chrome", "/usr/bin/google-chrome", "--html", "{html}", "--out", "{out}", "--widths", "{widths}", "--hash", "{hash}"],
    "capture": ["node", "{script}", "--chrome", "/usr/bin/google-chrome", "--url", "{url}", "--out", "{out}"]
  }
}
```

With `"commands": {}`, the engine can still build and publish HTML. The agent supplies a manual browser checklist. To redraw an existing page in this configuration, provide a screenshot.

Chromium normally runs with its sandbox enabled. If Chrome cannot start inside an agent sandbox that already isolates the process, the `browser_args` option can supply `--single-process` and `--no-sandbox` for that environment. Capture rejects flags that change proxy routing, bypass isolation, or launch external programs.

## 5. Network

Building, checking, and publishing run offline. The browser check also runs offline and blocks external requests from the generated file.

Capturing a public page contacts the URL you approve. The capture command checks destination addresses and redirects through its egress proxy. It refuses local names and non-public IP addresses. Without an upstream proxy it connects to the address it checked. If `HTTPS_PROXY` or `HTTP_PROXY` is set, the upstream proxy also controls access. Set `require_proxy` to require one of these variables. `ALL_PROXY` is ignored.

## 6. Fonts

Wireframe uses Pretendard 1.3.9 Regular and Bold for text measurements. The original files and the SIL Open Font License 1.1 ship in `assets/fonts/`. The environment check verifies the font hashes and sample text widths against the pinned values in `scripts/font_pins.json`.

Fonts are embedded in review HTML only when a font subsetter is configured. *Pretendard* is a Reserved Font Name. Modified or subset fonts may not be distributed under that name.

## 7. Doctor

Run `doctor` from the project root with the same Python interpreter your agent uses.

**macOS and Linux**

```sh
# Claude Code
.venv/bin/python -B .claude/skills/wireframe/scripts/wireframe.py doctor
# Codex
.venv/bin/python -B .agents/skills/wireframe/scripts/wireframe.py doctor
```

**Windows PowerShell**

```powershell
# Claude Code
.\.venv\Scripts\python.exe -B .claude\skills\wireframe\scripts\wireframe.py doctor
# Codex
.\.venv\Scripts\python.exe -B .agents\skills\wireframe\scripts\wireframe.py doctor
```

The checks cover the active configuration, Pillow, fonts, output directories, and each configured browser command, including Node.js, Playwright, and Chromium. Every failed check prints a `fix:` line. Exit code `0` means all configured checks passed. Exit code `4` means at least one failed.
