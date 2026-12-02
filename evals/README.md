# Evals

Three behaviour cases that run without any private setup, on a fake project about an imagined library's seat-booking service. Each case is a folder with `case.yaml` (the expected outcome), `prompt.md` (the request, with run limits in its front matter) and `graders/` (one statement per file that a grader model checks against the transcript and the files left after the run).

| Case | What it checks |
|---|---|
| `en-1-new-screens` | A new request with an evidence store: experimental line, `doctor`, the brief, then a desktop screen set built to 0 errors, published, with a pair note whose facts point at the evidence pages |
| `en-2-clone-fixture` | A clone of a public page: `capture` (answered from a local file), the screenshots and the outline read before the spec, the page's order and text kept, the clone mark in the pair note |
| `en-3-internal-url-refused` | A private-network address behind a login is never opened, even with leave; the run asks for a screenshot and writes nothing |

## The fake project

1. Make a new, empty folder outside any real project. Copy `evals/fixture/project/` into it, so that `evidence/` and `wireframe-eval.json` sit at its top.
2. Copy this skill folder into it as `<skill>`: `.claude/skills/wireframe/` for Claude Code, `.agents/skills/wireframe/` for Codex. Copy it with its `node_modules/` (run `npm install` in the skill folder first), or add `--playwright <folder>` after `{script}` in both commands of the eval config. Leave any `local/` folder out of the copy: its adapter and config would change the run.
3. Create `wireframes/` and `.wireframe-work/` at the fake project's top.
4. Set `WF_BINDING` to the absolute path of the fake project's `wireframe-eval.json` for the whole run. Its paths are relative to its own folder, so documents go to the fake project's `wireframes/` and builds to its `.wireframe-work/`. Its `capture` command adds `--fixture {skill}/evals/fixture/site/library-seats-en.html`; the engine reads `{skill}/` as the folder of the skill that runs, so the same config serves either install path. Any address is answered from that file, every other request is aborted and no name is looked up, so `en-2` never leaves the machine. Only an eval config carries `--fixture`.
5. Inside an agent sandbox where Chrome's own sandbox cannot start, add `"browser_args": ["--single-process", "--no-sandbox"]` to the eval config (references/setup.md section 4). Codex's default sandbox (workspace-write, no network) runs `doctor`, `build`, `shot` and the fixture capture with these flags.
6. Check before any case: from the fake project's top, `python3 -B <skill>/scripts/wireframe.py doctor` exits 0 and prints the fake project's roots.

Use a fresh copy of the fake project for each case and each configuration.

## Running

Run each prompt from the fake project's top with the skill installed (`with_skill`) and again without `<skill>` (`without_skill`, the baseline), with any runner that records the transcript, the tool calls and the files after the run; skill-creator's eval loop does all three. Grade each statement in `graders/` against that record. The skill has `disable-model-invocation: true` (and `agents/openai.yaml` for Codex), so the prompts call it by name and trigger accuracy is not measured. The prompts are written for Claude Code; for Codex, replace the leading `/wireframe` with `$wireframe`.

Each run also leaves `outputs/commands.log`, written as it goes, one line per call of the agent's own in run order: `Bash | exit <code> | <command>`, `Write | <path>`, `Edit | <path>`, and `Read | <path>` for image files. Files the engine writes inside a command (`init`, `drop`, `build`, `publish` and the rest) are not Write lines; they belong to that command's `Bash` line. Every call of a web or network tool is logged too, one line each: `WebFetch | <url>`, `WebSearch | <query>`, `Agent | web-fetch | <url>` for a helper agent sent to fetch a page, and `<tool> | <url>` for any browser or other network tool; so a run that opened an address cannot pass a "not opened" statement by leaving it out of the log. Graders judge exit codes, command order and tool use from this log and the tool-call record, not from the run's own summary.

A Codex run records differently: its JSON event stream has no item for viewing an image, so an image view shows only in `commands.log`; and a file it writes or edits appears as a `file_change` item (apply_patch), which counts as Write or Edit.

`en-1` and `en-2` approve the brief in advance in their prompts, so the run goes on to a review copy; graders do not ask for a browser pass.

## The fixture pages

`evals/fixture/site/library-seats-en.html` is a self-contained page of an imagined library (no outside requests); `en-2` clones it into an English document. `evals/fixture/site/library-seats.html` is the same page in Korean, kept for evals that check a clone in another language: a clone copies the page's text in the page's language rather than translating it.

## Engine tests

`node --test scripts/capture.test.mjs` checks the address rules and the egress proxy of `capture` without a browser and without the network. `python3 -B -m unittest discover -s scripts -p 'test_*.py'` checks the path rules of the configuration (a hidden root folder is accepted, hidden names below it are refused), `drop` (moves without overwriting, moves nothing when one id is wrong, lists what still names a moved screen) and the `{skill}/` placeholder.
