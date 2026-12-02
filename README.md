# wireframe

An agent skill that draws monochrome wireframe review documents as single offline HTML files. Every fact in a document is traced to a page of your evidence store, and every frame is measured by the engine before anyone looks at it: text that overflows, controls that overlap, touch targets that are too small and links that lead nowhere fail the build.

Formats: desktop or phone screen sets (`screens`), one screen beside its reasons (`board`), a task step by step (`walkthrough`), a task as a map of arrows (`wireflow`), a site map (`sitemap`), a classification tree (`treemap`) and its tables (`catalog`), and box-and-arrow processes (`flow`). A public web page or a screenshot can be cloned into an editable grey draft. All formats are still experimental.

It is not for slide decks, one-pagers, standalone diagrams or coloured mockups.

## Example

```text
/wireframe Draw the phone screens for booking a library seat: rooms, seat map, confirm, my bookings. Evidence: notes/booking-rules.md
```

(In Codex, `$wireframe` instead of `/wireframe`.) The agent checks its tools, proposes a brief (formats, canvas, the screens and states to draw, which evidence page backs what) and waits for your approval. It then writes the spec under `wireframes/<folder>/src/` from a starter project, builds and looks at every frame until the build is clean, and publishes `wireframes/<folder>/<folder>.html` with a pair note `<folder>.md` that keeps the brief, the fact tables with their evidence lines, and what is left to review.

## Requirements

- Python 3.9 or later with Pillow 10.1 or later.
- Node 18 or later and `playwright-core` (installed below) for the browser pass and for cloning a page. To work without them, set `"commands": {}` in the configuration: documents still build, the agent hands you a short list to check in a browser instead, and a page can be cloned only from a screenshot.

## Install

```sh
pip install -r requirements.txt
npm install
npx playwright-core install chromium     # unless you point the config at your own Chrome
```

Put the folder where your agent finds skills:

- Claude Code: `.claude/skills/wireframe/` in a project, or `~/.claude/skills/wireframe/` for all projects. Call it as `/wireframe`.
- Codex: `.agents/skills/wireframe/` in a project, or `~/.agents/skills/wireframe/` for all projects (`~/.codex/skills/wireframe/` is read too). Call it as `$wireframe`.

The skill runs only when called by name; `agents/openai.yaml` keeps Codex from invoking it implicitly too.

## Configure

Settings are looked up in this order, the first one found wins:

1. the JSON file named by the `WF_BINDING` environment variable;
2. `local/wireframe.json` in the skill folder;
3. `wireframe.json` in the current directory;
4. built-in defaults: documents in `./wireframes`, builds in `./.wireframe-work`.

Every key is optional; an unknown key is refused. The keys (`output_root`, `work_root`, `fonts_dir`, `commands`, `deny_names`, `leak_patterns`, `browser_args`, `capture_locale`, `require_proxy`, `evidence_label`) are described in [references/setup.md](references/setup.md).

`local/` is for one installation's own rules and is ignored by git: `local/wireframe.json` for values, and `local/adapter.md` for instructions the agent reads before it starts (for example where your evidence lives or what language to talk in).

## Doctor

```sh
python3 -B <skill>/scripts/wireframe.py doctor
```

checks the configuration, Pillow, the fonts, the output and work folders, and each browser command (Node, `playwright-core`, the browser). Each failure prints a `fix:` line. The agent runs it first and stops when it fails.

### Inside an agent sandbox

Chrome's own sandbox often cannot start inside an agent's sandbox. If `shot` or `capture` fails to launch the browser there, add

```json
"browser_args": ["--single-process", "--no-sandbox"]
```

to the configuration. Do this only where the agent sandbox already confines the process.

## Network

- Building, checking and publishing never touch the network. The browser pass opens the published file offline, and the file's own content policy allows no fetch.
- `capture` (cloning a page) is the only command that goes online, and only for an address you agreed to open. Local, private-network and link-local addresses are refused, as are names that resolve to them. Every connection of its browser goes through an egress proxy inside the command, which resolves each name once per run and refuses a non-public answer. Without an upstream proxy it connects to the address it checked; with `HTTPS_PROXY` or `HTTP_PROXY` set it tunnels to the host name through that proxy, whose allow list then decides. `ALL_PROXY` is not read. Set `require_proxy` to make the proxy compulsory.

## Fonts

Frames are measured with Pretendard 1.3.9, so the engine checks the two faces against pinned hashes. They ship unmodified in `assets/fonts/` under the SIL Open Font License 1.1 (`assets/fonts/OFL.txt`). "Pretendard" is a Reserved Font Name: a modified or subset face may not be distributed under that name.

## Layout

| Path | What |
|---|---|
| `SKILL.md` | The instructions the agent follows |
| `references/` | Rules the agent reads when a step needs them: the spec, each format, text, provenance, verification, cloning, setup |
| `scripts/wireframe.py` | The engine (Python, Pillow): `doctor`, `formats`, `init`, `drop`, `build`, `png`, `measure`, `facts`, `publish`, `check`, `shot`, `capture`, `clone-check` |
| `scripts/shot.mjs`, `scripts/capture.mjs`, `scripts/egress.mjs` | The browser pass, the page capture and its egress proxy (Node, Playwright) |
| `assets/` | The page shell, styles, locales (`en`, `ko`), starter projects and fonts |
| `evals/` | Behaviour evals on a fake project ([evals/README.md](evals/README.md)) |
| `agents/openai.yaml` | Codex settings |
| `local/` | Your installation's config and adapter (not in git) |

## Licence

MIT ([LICENSE](LICENSE)). The fonts keep their own licence (`assets/fonts/OFL.txt`).
