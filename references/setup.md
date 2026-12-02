# Setup

How the skill is installed and configured. Read when `doctor` fails, when a command is missing, or when the person asks how to set the skill up. The person installs and configures; the agent runs `doctor`, hands over its fix lines and changes nothing here during a run.

## Contents

1. [Install](#1-install)
2. [Configuration](#2-configuration)
3. [Keys](#3-keys)
4. [Browser commands](#4-browser-commands)
5. [Network](#5-network)
6. [Fonts](#6-fonts)
7. [Doctor](#7-doctor)

## 1. Install

Requirements:

- Python 3.9 or later with Pillow 10.1 or later.
- Node 20 or later with `playwright-core` 1.63.0 for the browser pass and the capture.
- Node 22.20 or later only to run the `skills` installer (1.10.0) below.

The folder goes where the agent finds skills. The folder name is the skill's name.

| Agent | In a project | For every project | Called as |
|---|---|---|---|
| Claude Code | `.claude/skills/wireframe/` | `~/.claude/skills/wireframe/` | `/wireframe` |
| Codex | `.agents/skills/wireframe/` | `~/.agents/skills/wireframe/` (`~/.codex/skills/wireframe/` is read too) | `$wireframe` |

The skill runs only when called by name: `disable-model-invocation` in SKILL.md, and `agents/openai.yaml` for Codex.

### Add the skill

From the project's top folder, with the installer. It asks before it writes.

```sh
npx skills add purpleeddy/wireframe --skill wireframe -a claude-code   # Codex: -a codex
```

Add `-g` to install for every project. Without the installer, clone the repository into the folder of the table above:

```sh
git clone https://github.com/purpleeddy/wireframe.git .claude/skills/wireframe   # Codex: .agents/skills/wireframe
```

### First-time setup

Required once per project, from the project's top folder (macOS or Linux). Set `WF_SKILL_DIR` to the folder the skill went to.

```sh
WF_SKILL_DIR=.claude/skills/wireframe          # Codex: .agents/skills/wireframe
test -d .venv || python3 -m venv .venv         # an existing .venv is kept
. .venv/bin/activate
python3 -m pip install -r "$WF_SKILL_DIR/requirements.txt"
(cd "$WF_SKILL_DIR" && npm install && npx playwright-core install chromium)
mkdir -p wireframes .wireframe-work
python3 -B "$WF_SKILL_DIR/scripts/wireframe.py" doctor
```

- The engine runs with the `python3` the agent finds. Start the agent from the shell where the environment is active (`. .venv/bin/activate && claude`, or `&& codex`). A system-wide Python with Pillow 10.1 or later works too.
- `npm install` puts `playwright-core` in the skill folder, where the browser commands load it. `npx playwright-core install chromium` downloads Playwright's Chromium into the user's cache. Skip it when the config names an installed Chrome with `--chrome` (section 4), or when the browser commands are left unbound.
- `wireframes/` and `.wireframe-work/` are the default roots (section 2). `doctor` fails until both exist.

## 2. Configuration

Settings are looked up in this order, the first one found wins:

1. the JSON file the `WF_BINDING` environment variable names;
2. `local/wireframe.json` in the skill folder;
3. `wireframe.json` in the current directory;
4. the built-in defaults.

A relative path in a file is read against that file's folder; a default path against the current directory. An unknown key, or a value of the wrong kind, stops every command with a line naming the key. With no file at all, documents go to `./wireframes/` and builds to `./.wireframe-work/`; create both folders, or `doctor` says to.

`local/` is the place for an installation's own rules: `local/wireframe.json` for values, and `local/adapter.md` for rules the agent reads before step 1 (SKILL.md 'Environment'). Both stay out of version control.

## 3. Keys

Every key is optional.

| Key | Default | Meaning |
|---|---|---|
| `output_root` | `./wireframes` | One folder per document: `src/`, the pair note, the review copy |
| `work_root` | `./.wireframe-work` | Builds, PNGs, previews, browser results and captures; safe to delete, except `<folder>/dropped/`: screens moved out by `drop` (spec.md section 1) stay until the document is final or the person has looked at them |
| `fonts_dir` | `<skill>/assets/fonts` | The two pinned faces (section 6) |
| `commands` | `shot` and `capture` below | Name → list of arguments, run without a shell. A placeholder (`{script}`, `{html}`, `{out}`, `{url}`, `{widths}`, `{hash}`; for `subset`, `{font}`, `{text}`, `{out}`) is filled in only when it is a whole argument; an argument that begins with `{skill}/` begins at the skill folder |
| `deny_names` | none | A regular expression; a project or path part it matches is refused. Names starting with `.` or `_` are always refused |
| `leak_patterns` | `[]` | Extra patterns `publish` and `check --html` treat as leaks, each a regular expression or `{"name": "home_path", "pattern": "/(?:Users\|home)/[\\w.-]+/"}`; the name shows in the report (`leak home_path: 1`). The built-in checks (secrets, fetching references, `file:` URLs, content outside the expected tags, frame hashes) always run |
| `browser_args` | `[]` | Extra Chrome flags for `shot` and `capture`, each starting with `--` |
| `capture_locale` | the project's locale, else `en-US` | The language a captured page is asked for; `capture --locale` overrides it |
| `require_proxy` | `false` | `capture` refuses to run unless `HTTPS_PROXY` or `HTTP_PROXY` is set |
| `evidence_label` | `"Location"` | Heading of the evidence column in the tables `facts` prints |

A source row names its evidence page with `location`; `wiki` is still read as an older name of the same key.

Example, with paths relative to the file:

```json
{
  "output_root": "docs/wireframes",
  "work_root": ".wireframe-work",
  "deny_names": "(?i)(private|secret)",
  "leak_patterns": [{"name": "home_path", "pattern": "/(?:Users|home)/[\\w.-]+/"}],
  "evidence_label": "Evidence page"
}
```

## 4. Browser commands

The defaults:

```json
"commands": {
  "shot": ["node", "{script}", "--html", "{html}", "--out", "{out}", "--widths", "{widths}", "--hash", "{hash}"],
  "capture": ["node", "{script}", "--url", "{url}", "--out", "{out}"]
}
```

A `commands` object in a config replaces this whole default set, not single entries: name every command you want, and `"commands": {}` leaves `shot` and `capture` unbound. Both defaults load `playwright-core` from the skill folder and run Playwright's own Chromium (its headless shell when only that is installed). Two arguments are optional: `--playwright <folder>` loads `playwright-core` from that folder's `node_modules` instead, and `--chrome <program>` runs that browser instead. A command left out of `commands` is not available: `shot` then ends with a list for the person to check by hand, and `capture` asks for a screenshot.

Chrome runs sandboxed and multi-process by default. Inside an agent's own sandbox Chrome's sandbox often cannot start; then add `"browser_args": ["--single-process", "--no-sandbox"]`. Only do so where the agent sandbox already confines the process. `capture` refuses flags that would route traffic or name lookups around its egress proxy or loosen the page's isolation (`--proxy-…`, `--host-resolver-rules`, `--remote-debugging-…`, `--user-data-dir`, `--load-extension`, `--ignore-certificate-errors` and the like), and flags that make Chrome run another program (`--renderer-cmd-prefix` and every other `--…cmd-prefix`, `--gpu-launcher` and every other `--…launcher`, `--browser-subprocess-path`; the full list is `UNSAFE_FLAG` in `scripts/capture.mjs`).

A font subsetter may be named as `commands.subset` (verification.md 'Fonts in the file'). Without it `publish` embeds no font and says so.

## 5. Network

- `build`, `png`, `publish`, `check` and `shot` reach no network. `shot` opens the published file with every outside request blocked, and the file's own content policy (a meta tag in its head) allows no fetch.
- `capture` is the only command that does, and only for an address the person agreed to open (clone.md section 2). Every connection of its browser goes through an egress proxy inside the command: local names and non-public addresses are refused, each name is resolved once per run, and without an upstream proxy it connects to the address it checked. With `HTTPS_PROXY` or `HTTP_PROXY` set it tunnels to the host name through that proxy after the same check, so that proxy's allow list decides; `ALL_PROXY` is not read. Set `require_proxy` to make the proxy compulsory.
- `capture --fixture <file.html>` (eval configs only) answers the address from a local file and aborts every other request.

## 6. Fonts

Frames are measured with Pretendard 1.3.9 (Regular and Bold), and a width measured with another face is worthless, so `doctor` compares both files with `scripts/font_pins.json` and fails on any other file. The two faces ship in `assets/fonts/` unmodified, with their licence (`assets/fonts/OFL.txt`, SIL Open Font License 1.1). "Pretendard" is a Reserved Font Name: a subset or otherwise modified face may not be distributed under that name, so a subset command's output stays inside the published document and is not shipped as a font file.

## 7. Doctor

`python3 -B <skill>/scripts/wireframe.py doctor`, run from the project's top folder with the same Python the agent uses, prints one line per check: the configuration in force, Pillow, the fonts, the two roots, and for each browser command its program, script, Node, `playwright-core` and browser. Each failure is followed by a `fix:` line. Exit 0 means everything a run needs is in place; any failure makes it exit 4. A command left unbound (`"commands": {}`) is not checked and is not a failure.
