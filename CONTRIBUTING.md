# Contributing

Thanks for helping. Before you open a pull request:

1. Run `python3 -B scripts/wireframe.py doctor` from a test project and make sure it exits 0.
2. Run `node --test scripts/capture.test.mjs` (no browser and no network needed) and `python3 -B -m unittest discover -s scripts -p 'test_*.py'`, and make sure both pass.
3. Run the evals in `evals/` that touch your change ([evals/README.md](evals/README.md)), with and without the skill, in a fake project.
4. When you change the engine, build the starters (`init` each format, then `build`, `png`, `publish`, `check --html`) and compare the outputs with a build from before your change: the same spec must give the same bytes.

Rules for the content:

- Write the skill, its references, code comments and evals in English. Locale strings and examples of another language belong in `assets/locale/` and in the examples that show that locale.
- No personal data: no names, paths, hostnames, accounts or tokens of real people or organisations, and no real sites in examples or fixtures (use `example.org` addresses and invented content).
- Before a pull request, run a hygiene check over the tree with a deny list of your own private words, paths and hostnames (any grep over the files will do), and fix every hit.
- Keep `SKILL.md` short; put detail in `references/` and link it from the table at the end of `SKILL.md`.
- Never commit `local/`, `node_modules/`, `.wireframe-work/` or `wireframes/`.
