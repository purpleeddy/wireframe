#!/usr/bin/env python3
"""Build, inspect and publish wireframe documents.

Exit codes: 0 clean, 1 errors found, 2 usage or path refusal, 3 leak or blocked content
(nothing published), 4 tool failure.
"""
import argparse
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

CLEAN, ERRORS, USAGE, BLOCKED, FAILED = range(5)
NOT_OPENED = 3                  # capture.mjs: the page could not be opened (not the engine's BLOCKED)
SHOT_SECONDS = 600
CAPTURE_SECONDS = 300           # capture.mjs stops itself at 240
ROUTE = re.compile(r'#[\w\-./%~]*')
PILLOW_MIN = (10, 1)            # ImageFont.truetype with a fractional size
PLAYWRIGHT_MIN = (1, 48)        # BrowserContext.routeWebSocket
NODE_MIN = 18
SCRIPTS = pathlib.Path(__file__).resolve().parent
PROXY_ENV = ('HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy')

try:
    import PIL
    from PIL import Image, ImageDraw
except ImportError as missing:          # without Pillow nothing can be measured
    print(f'failed: Pillow is not installed for {sys.executable} ({missing}). '
          f'Install it: {sys.executable} -m pip install -r {SCRIPTS.parent / "requirements.txt"}', file=sys.stderr)
    sys.exit(FAILED)

import wf_binding           # noqa: E402  (after the Pillow check, so its absence is said plainly)
import wf_build             # noqa: E402
import wf_clone             # noqa: E402
import wf_facts             # noqa: E402
import wf_fonts             # noqa: E402
import wf_publish           # noqa: E402
import wf_spec              # noqa: E402
from wf_checks import SLUG  # noqa: E402
from wf_tokens import ASSETS, DEFAULT_PROFILE, PROFILES, SANS       # noqa: E402

SHEET_WIDTH, SHEET_SCALE, SHEET_TOUCH, SHEET_GAP, SHEET_LABEL = 1848, 0.5, 0.75, 12, 28      # a touch frame is narrow: at half size its text is lost
_UMASK = os.umask(0)
os.umask(_UMASK)


def _write(path, data):
    """Write through a temporary file so a reader never sees half of an output. The temporary
    file is created new and exclusive in the target's folder (no name to plant a symlink on),
    and the rename replaces a link at the target instead of writing through it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, staged = tempfile.mkstemp(dir=path.parent, prefix=f'.{path.name}.', suffix='.tmp')
    try:
        with os.fdopen(handle, 'wb') as out:
            out.write(data.encode('utf-8') if isinstance(data, str) else data)
        os.chmod(staged, 0o666 & ~_UMASK)
        os.replace(staged, path)
    except BaseException:
        pathlib.Path(staged).unlink(missing_ok=True)
        raise


def _save(image, path):
    """A PNG written the way _write writes any output."""
    buffer = io.BytesIO()
    image.save(buffer, 'PNG')
    _write(path, buffer.getvalue())


def _built(binding, name):
    """Load and build a project; returns (project folder, build)."""
    folder = binding.project(name)
    if not (folder / 'src').is_dir():
        raise wf_binding.Refused(f'{folder} has no src folder: create the project with init')
    wf_fonts.use(binding.fonts_dir)
    return folder, wf_build.build(wf_spec.load(folder))


def _say(build, verb):
    for problem in build.problems:
        print(problem.line())
    drawn = f'{len(build.diagrams)} of {len(build.project.flows)}' if build.project.flows else 0
    left = build.elsewhere      # screens marked for a canvas the project is not drawn on: said, so a missing frame is never a surprise
    print(f'{verb} {build.project.name}: {_counted(len(build.frames), len(build.items.items), len(build.project.screens) - len(left), drawn)} · '
          + (f'{len(left)} left out ({", ".join(sorted(set(left.values())))}) · ' if left else '')
          + f'{len(build.errors)} errors · {len(build.warnings)} warnings')
    return ERRORS if build.errors else CLEAN


def _counted(frames, items, screens=None, diagrams=0):
    """What a document holds, in words: its frames, its items, its diagrams."""
    parts = [f'{frames} frames' if screens is None else f'{frames} of {screens} frames'] if frames or screens or not (items or diagrams) else []
    return ' · '.join(parts + ([f'{items} items'] if items else []) + ([f'{diagrams} diagrams'] if diagrams else []))


def _version(text):
    return tuple(int(part) for part in re.findall(r'\d+', text)[:3])


def _option(command, name):
    """The value after `--name` in a command, or None."""
    return command[command.index(f'--{name}') + 1] if f'--{name}' in command[:-1] else None


def _playwright(start):
    """(folder, version) of the playwright-core that Node would load from `start`, or None."""
    for folder in (start, *start.parents):
        manifest = folder / 'node_modules' / 'playwright-core' / 'package.json'
        if manifest.is_file():
            try:
                return manifest.parent, json.loads(manifest.read_text(encoding='utf-8')).get('version', '')
            except (OSError, json.JSONDecodeError):
                return manifest.parent, ''
    return None


def _headless_shell(full):
    """The headless shell Playwright installs beside its full Chromium (`chromium_headless_shell-<build>`), or None.
    A headless launch without --chrome runs the shell, so either one is a usable browser."""
    for parent in pathlib.Path(full).parents:
        build = re.fullmatch(r'chromium-(\d+)', parent.name)
        if build:
            root = parent.parent / f'chromium_headless_shell-{build[1]}'
            for exe in sorted(root.glob('*/chrome-headless-shell*')) if root.is_dir() else []:
                if exe.name in ('chrome-headless-shell', 'chrome-headless-shell.exe') and exe.is_file() and os.access(exe, os.X_OK):
                    return exe
            return None
    return None


def _check_command(name, command):
    """[(ok, what, fix)] for one browser command: the program, the script, Node, playwright-core and the browser."""
    found, script = [], SCRIPTS / f'{name}.mjs'
    program = shutil.which(command[0])
    found.append((bool(program), f'{name}: program {command[0]}' + (f' ({program})' if program else ' not found'),
                  f'install {command[0]} or put its full path first in commands.{name}'))
    if name not in ('shot', 'capture'):         # another command (a font subsetter): its program is all there is to check
        return found
    if '{script}' in command:
        found.append((script.is_file(), f'{name}: script {script}', 'reinstall the skill: the script is part of it'))
    if program and pathlib.Path(program).name.startswith('node'):
        try:
            said = subprocess.run([program, '--version'], capture_output=True, text=True, timeout=20).stdout.strip()
        except (OSError, subprocess.TimeoutExpired) as error:
            said = str(error)
        ok = bool(_version(said)) and _version(said)[0] >= NODE_MIN
        found.append((ok, f'{name}: node {said}', f'install Node {NODE_MIN} or later (https://nodejs.org)'))
    start = pathlib.Path(_option(command, 'playwright') or SCRIPTS.parent).expanduser()
    held = _playwright(start.resolve())
    ok = held is not None and _version(held[1]) >= PLAYWRIGHT_MIN
    found.append((ok, f'{name}: playwright-core ' + (f'{held[1]} in {held[0]}' if held else f'not found from {start}'),
                  f'run "npm install" in {SCRIPTS.parent} (package.json pins it), or point --playwright in commands.{name} '
                  f'at a folder whose node_modules holds playwright-core {".".join(map(str, PLAYWRIGHT_MIN))} or later'))
    chrome = _option(command, 'chrome')
    if chrome:
        ok = os.path.isfile(chrome) and os.access(chrome, os.X_OK)
        found.append((ok, f'{name}: chrome {chrome}', f'fix the --chrome path in commands.{name} (after a browser update the '
                                                       'build number in it changes), or drop --chrome to use Playwright\'s own browser'))
    elif held and program and pathlib.Path(program).name.startswith('node'):
        probe = ('const {chromium}=require(process.argv[1]);const p=chromium.executablePath();'
                 'console.log(require("fs").existsSync(p)?"ok "+p:"missing "+p)')
        try:
            said = subprocess.run([program, '-e', probe, str(held[0])], capture_output=True, text=True, timeout=30).stdout.strip()
        except (OSError, subprocess.TimeoutExpired) as error:
            said = f'missing ({error})'
        if not said.startswith('ok ') and said.startswith('missing '):
            shell = _headless_shell(said[len('missing '):])
            said = f'ok {shell} (headless shell)' if shell else said
        found.append((said.startswith('ok '), f'{name}: browser {said[3:] if said.startswith("ok ") else said or "unknown"}',
                      f'run "npx playwright-core install chromium" in {SCRIPTS.parent}, or name a Chrome with --chrome in commands.{name}'))
    return found


def doctor(args, binding):
    """Check every dependency; print a fix line under each failure."""
    checks = [(True, f'config   {binding.source or "built-in defaults (no WF_BINDING, local/wireframe.json or ./wireframe.json)"}', '')]
    version = _version(PIL.__version__)
    checks.append((version >= PILLOW_MIN, f'pillow   {PIL.__version__}, BASIC layout',
                   f'{sys.executable} -m pip install --upgrade "Pillow>={".".join(map(str, PILLOW_MIN))}"'))
    try:
        wf_fonts.use(binding.fonts_dir)
        checks.append((True, f'fonts    pinned files and probe widths match ({binding.fonts_dir})', ''))
    except (OSError, wf_fonts.FontError) as error:
        checks.append((False, f'fonts    {error}', f'download {wf_fonts.PINS["source"]}, copy the two files into {binding.fonts_dir}, '
                                                    'or set fonts_dir in the configuration'))
    for label, root in (('output', binding.output_root), ('work', binding.work_root)):
        usable = root.is_dir() and os.access(root, os.W_OK)
        checks.append((usable, f'{label:8} {root}' + ('' if usable else ' (missing or read-only)'),
                       f'create the folder ({root}) or set {label}_root in the configuration'))
    for name, command in sorted(binding.commands.items()):
        checks += [(ok, f'command  {what}', fix) for ok, what, fix in _check_command(name, command)]
    for ok, what, fix in checks:
        print(f'{"ok  " if ok else "FAIL"} {what}')
        if not ok:
            print(f'     fix: {fix}')
    return CLEAN if all(ok for ok, _, _ in checks) else FAILED


def formats(args, binding):
    for name, entry in wf_spec.FORMATS.items():
        built = 'built' if entry['kit'] else 'not built yet'
        print(f'{name:12} {entry["status"]:13} {built:14} {entry["use"]}')
    return CLEAN


def init(args, binding):
    """Copy the starter of the formats asked for. Existing files are kept as they are."""
    wanted = args.format.split(',')
    unbuilt = [f for f in wanted if not wf_spec.FORMATS.get(f, {}).get('kit')]
    if unbuilt:
        print(f'refused: {unbuilt} cannot be started; run "formats" for the formats that are built', file=sys.stderr)
        return USAGE
    reads = {wf_spec.FORMATS[name]['reads'] for name in wanted}
    touch = PROFILES[args.canvas].touches       # a phone project starts from the phone starter
    starters = [ASSETS / ('starter-phone' if touch else 'starter')] if 'screens' in reads else []
    starters += [ASSETS / 'starter-facts'] if 'items' in reads else []
    starters += [ASSETS / 'starter-flow'] if 'flows' in reads else []
    target, files = binding.project(args.project) / 'src', {}
    for starter in starters:        # a document of frames and facts starts from both starters
        for source in sorted(p for p in starter.rglob('*') if p.is_file()):
            name, data = source.relative_to(starter), source.read_text(encoding='utf-8')
            if name in files:       # project.json and sources.json: the first starter's entries stay, the second adds its own
                first, second = json.loads(files[name]), json.loads(data)
                joined = {**second, **first, **({'outline': {**second['outline'], **first['outline']}} if 'outline' in first else {})}
                data = json.dumps(joined, ensure_ascii=False, indent=2) + '\n'
            files[name] = data
    for name, data in files.items():
        path = target / name
        if path.exists():
            print(f'kept    {path.relative_to(target.parent)}')
            continue
        if path.name == 'project.json':
            meta = dict(json.loads(data), formats=wanted, **({'canvas': args.canvas} if touch and 'screens' in reads else {}))
            data = json.dumps(meta, ensure_ascii=False, indent=2) + '\n'
        _write(path, data)
        print(f'created {path.relative_to(target.parent)}')
    return CLEAN


def drop(args, binding):
    """Move starter screens the brief does not use from src/screens/ to <work>/<folder>/dropped/.
    Nothing is deleted or overwritten; places in src/ that still name a moved screen are listed,
    and build reports each of them as an error until it is rewritten."""
    folder = binding.project(args.project)
    if not (folder / 'src' / 'screens').is_dir():
        raise wf_binding.Refused(f'{folder} has no src/screens folder: create the project with init')
    moving = {}
    for sid in args.screens:        # every id is checked before anything moves
        if not SLUG.match(sid):
            raise wf_binding.Refused(f'{sid!r} is not a screen id')
        path = binding.project(pathlib.Path(folder.name, 'src', 'screens', f'{sid}.json'))
        if not path.is_file():
            raise wf_binding.Refused(f'{path.relative_to(folder)} is not a file: nothing was moved')
        moving[sid] = path
    for sid, path in moving.items():
        target, n = binding.work(folder, 'dropped', f'{sid}.json'), 1
        while target.exists():      # an earlier drop of the same id is kept
            n += 1
            target = binding.work(folder, 'dropped', f'{sid}-{n}.json')
        _write(target, path.read_bytes())
        path.unlink()
        print(f'dropped {path.relative_to(folder)} → {target}')
    src = folder / 'src'
    named = [(f'{spec.relative_to(src).as_posix()} {at}', sid) for spec in sorted(src.rglob('*.json')) if not spec.is_symlink()
             for at, sid in _naming(_json(spec), set(moving))]
    for where, sid in named:
        print(f'named   {sid!r} at {where}')
    print(f'drop {folder.name}: {_many(len(moving), "screen")} moved · {_many(len(named), "mention")} left in src/'
          + (': rewrite or remove each before build' if named else ''))
    return CLEAN


def _many(count, noun):
    return f'{count} {noun}' + ('' if count == 1 else 's')


def _json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):       # a broken file is build's to report
        return None


def _naming(data, ids, at=''):
    """(key path, id) of every string value in `data` that is one of `ids`."""
    if isinstance(data, str):
        return [(at, data)] if data in ids else []
    items = data.items() if isinstance(data, dict) else enumerate(data) if isinstance(data, list) else ()
    return [hit for key, value in items
            for hit in _naming(value, ids, f'{at}[{key}]' if isinstance(key, int) else f'{at}.{key}' if at else key)]


def measure(args, binding):
    wf_fonts.use(binding.fonts_dir)
    width = wf_fonts.width(args.text, args.size, args.bold, args.mono)
    face = 'mono' if args.mono else 'bold' if args.bold else 'regular'
    print(f'{width:.1f}px · size {args.size:g} · {face} · {len(args.text)} characters')
    return CLEAN


def build(args, binding):
    folder, built = _built(binding, args.project)
    frames = binding.work(folder, 'frames')
    renders = dict(_renders(built.frames))      # a second canvas of a screen is written as <id>@<canvas>
    if frames.is_dir():
        for stale in frames.glob('*.svg'):       # a frame whose screen was removed must not linger
            if stale.stem not in renders:
                stale.unlink()
    for name, (_, render) in renders.items():
        _write(frames / f'{name}.svg', render.svg)
    _write(binding.work(folder, 'build.json'), json.dumps(built.report(), ensure_ascii=False, indent=1) + '\n')
    return _say(built, 'build')


def _renders(frames):
    """(name, (group, render)) of every picture, grouped by canvas, full-length renders apart."""
    for name, frame, render in wf_build.renders(frames):
        render.touch = frame.touch
        yield name, (frame.canvas if render is frame else f'{frame.canvas} · full length', render)


def _contact_sheet(renders):
    """Every picture reduced, grouped by canvas so that tiles of one size share a grid: a
    wide frame at half size, a narrow touch frame at three quarters. A group is named when
    there is more than one."""
    groups = {}
    for group, render in renders:
        groups.setdefault(group, []).append(render.image(SHEET_TOUCH if render.touch else SHEET_SCALE))
    label = SHEET_LABEL if len(groups) > 1 else 0
    blocks = []
    for name, tiles in groups.items():
        cell_w, cell_h = max(t.width for t in tiles), max(t.height for t in tiles)
        columns = max(1, (SHEET_WIDTH - SHEET_GAP) // (cell_w + SHEET_GAP))
        blocks.append((name, tiles, cell_w, cell_h, columns, -(-len(tiles) // columns)))
    width = max(SHEET_GAP + min(columns, len(tiles)) * (cell_w + SHEET_GAP) for _, tiles, cell_w, _, columns, _ in blocks)
    height = SHEET_GAP + sum(label + lines * (cell_h + SHEET_GAP) for _, _, _, cell_h, _, lines in blocks)
    sheet, top = Image.new('RGB', (max(width, 480) if label else width, height), 'white'), SHEET_GAP      # room for a group's name
    for name, tiles, cell_w, cell_h, columns, lines in blocks:
        if label:
            ImageDraw.Draw(sheet).text((SHEET_GAP, top + 4), f'{name} · {len(tiles)}', font=wf_fonts.face(15, True), fill='#4a4a4a')
            top += label
        for i, tile in enumerate(tiles):
            sheet.paste(tile, (SHEET_GAP + (i % columns) * (cell_w + SHEET_GAP), top + (i // columns) * (cell_h + SHEET_GAP)))
        top += lines * (cell_h + SHEET_GAP)
    return sheet


def png(args, binding):
    """Rasters to look at. They show the display list, not a browser rendering."""
    folder, built = _built(binding, args.project)
    only = set(args.only.split(',')) if args.only else None
    order = [screen['id'] for screen in built.document['screens']]      # as the document shows them
    chosen = sorted((f for f in built.frames if only is None or f.id in only), key=lambda f: order.index(f.id))
    pictures = [(f'{name}.png', render.image) for name, (_, render) in _renders(chosen)]
    if args.sheet and chosen:
        pictures.append(('contact-sheet.png', lambda: _contact_sheet(pair for _, pair in _renders(chosen))))
    pictures += [(f'{name}.png', laid.image) for name, laid in built.trees.items()]
    pictures += [(f'flow-{name}.png', lambda laid=laid: laid.image(lambda node, k: None, 1.5)) for name, laid in built.flows.items()]
    pictures += [(f'map-{name}.png', lambda laid=laid: laid.image(_thumb)) for name, laid in (built.maps.items() if args.map else ())]
    for name, draw in pictures:
        target = binding.work(folder, 'png', name)
        _save(draw(), target)
        print(target)
    return _say(built, 'png')


def _thumb(node, k):
    """The picture in a node of a map: its frame without the caption strip. The frame is
    drawn larger and reduced, so its lines keep their weight at thumbnail size."""
    frame = node.picture
    if frame is None:
        return None
    scale = node.w / frame.width * k
    times = max(1, round(1 / scale))
    whole = frame.image(scale * times)
    return whole.crop((0, round(frame.top * scale * times), whole.width, whole.height)).reduce(times)


def facts(args, binding):
    """Print the fact table for the note kept beside the document. Nothing is written."""
    _, built = _built(binding, args.project)
    if built.errors:
        print(f'facts {built.project.name}: the build has {len(built.errors)} errors; run "build" and fix them first',
              file=sys.stderr)
        return ERRORS
    print(wf_facts.table(built, binding.evidence_label), end='')
    return CLEAN


def _report(found):
    """Print what an inspection found; return its exit code."""
    for kind, count in sorted(found.leaks.items()):
        print(f'leak {kind}: {count}')          # the count only: a leak is not repeated on the terminal
    for line in found.problems:
        print(f'error {line}')
    for line in found.warnings:
        print(f'warn {line}')
    return BLOCKED if found.leaks else ERRORS if found.problems else CLEAN


def publish(args, binding):
    """Write the preview, and with --review one file into the project folder."""
    folder, built = _built(binding, args.project)
    if built.errors:
        _say(built, 'publish')
        print('nothing published: the build has errors')
        return ERRORS
    faces = None
    if built.frames and binding.commands.get('subset'):        # the binding can cut the measured faces down: they then travel in the file
        try:
            faces = wf_publish.embed(built.document, binding.commands['subset'], wf_fonts.files(binding.fonts_dir),
                                     SANS.split(',')[0].strip(), binding.work(folder, 'fonts'))
        except wf_publish.SubsetFailed as failure:
            print(f'failed: {failure}', file=sys.stderr)
            print('nothing published')
            return FAILED
    html = wf_publish.assemble(built.document)
    private = [wf_facts.location(source) for source in built.project.sources.values() if isinstance(source, dict)]
    found = wf_publish.inspect(html, private, binding.leak_patterns)
    code = _report(found)
    if code != CLEAN:
        print('nothing published')
        return code
    targets = [binding.work(folder, 'preview.html')]
    if args.review:
        if found.over_review_limit:
            print(f'refused: a review copy holds at most {wf_publish.MAX_FRAMES} frames and '
                  f'{wf_publish.MAX_BYTES // 1048576} MB; this document has {found.frames} frames, '
                  f'{found.bytes / 1048576:.1f} MB. Split it into several documents.')
            return BLOCKED
        targets.append(binding.project(pathlib.Path(folder.name, f'{folder.name}.html')))
    for target in targets:
        _write(target, html)
        print(target)
    if built.frames:
        print(f'fonts: two faces embedded, cut to the characters drawn · {found.fonts / 1024:.0f} KB' if faces is not None else
              'fonts: none embedded · a reader without the measuring face sees their own, fitted to the measured widths')
    print(f'publish {folder.name}: {_counted(found.frames, found.items, None, found.diagrams)} · {found.bytes / 1024:.0f} KB · {len(built.warnings)} warnings')
    return CLEAN


def check(args, binding):
    """Inspect a published file without building anything."""
    path = binding.inside(args.html)
    if not path.is_file():
        raise wf_binding.Refused(f'{path} is not a file')
    found = wf_publish.inspect(path.read_text(encoding='utf-8'), extra=binding.leak_patterns)
    code = _report(found)
    print(f'check {path.name}: {_counted(found.frames, found.items, None, found.diagrams)} · {found.bytes / 1024:.0f} KB · '
          f'{sum(found.leaks.values())} leaks · {len(found.problems)} errors · {len(found.warnings)} warnings')
    return code


def _argv(command, places, binding, *extra):
    """A configured command with its placeholders filled in (a placeholder is a whole argument; `{skill}/`
    may begin one and stands for the skill folder), then the configuration's browser flags and `extra`
    arguments added at the end."""
    argv = [str(SCRIPTS.parent) + part[len('{skill}'):] if part.startswith('{skill}/') else places.get(part, part)
            for part in command]
    for flag in binding.browser_args:
        argv += ['--browser-arg', flag]
    return argv + list(extra)


def shot(args, binding):
    """The browser pass over the preview, with the command the configuration names. The engine starts no browser."""
    command = binding.commands.get('shot')
    if not command:
        print('shot: no browser command bound · not checked in a browser; hand the person the list in references/verification.md')
        return FAILED
    widths = args.width.split(',')
    if not all(w.isdigit() and 320 <= int(w) <= 3840 for w in widths) or args.hash and not ROUTE.fullmatch(args.hash):
        print('refused: --width takes whole numbers from 320 to 3840, comma-separated; --hash takes one "#route"', file=sys.stderr)
        return USAGE
    folder = binding.project(args.project)
    html, out = binding.work(folder, 'preview.html'), binding.work(folder, 'shot')
    if not html.is_file():
        raise wf_binding.Refused(f'{html} is not a file: run publish first')
    out.mkdir(parents=True, exist_ok=True)
    report = out / 'shot.json'
    report.unlink(missing_ok=True)         # a report left from an earlier pass must not be read as this one
    places = {'{script}': str(SCRIPTS / 'shot.mjs'), '{html}': str(html), '{out}': str(out),
              '{widths}': ','.join(widths), '{hash}': args.hash}
    try:
        done = subprocess.run(_argv(command, places, binding), capture_output=True, text=True, timeout=SHOT_SECONDS)
        seen = json.loads(report.read_text(encoding='utf-8')) if done.returncode in (CLEAN, ERRORS) and report.is_file() else None
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        print(f'failed: the browser command could not run: {error}', file=sys.stderr)
        return FAILED
    if seen is None:
        print(f'failed: the browser command gave no report (exit {done.returncode}): {(done.stderr or done.stdout).strip()[:200]}',
              file=sys.stderr)
        return FAILED
    for taken in seen['shots']:
        print(out / taken['file'])
    lines = ([f'error console {line}' for line in seen['console']] + [f'error script {line}' for line in seen['pageerrors']]
             + [f'error overflow at {wide["width"]}: {wide["hash"]} is {wide["scrollWidth"]} wide in {wide["clientWidth"]}'
                f' ({", ".join(wide["past"])})' for wide in seen['overflow']]
             + [f'error link {link["href"]} on {link["on"]} leads nowhere' for link in seen['links']['broken']]
             + [f'error blocked {url}' for url in seen['blocked']])
    for line in lines:
        print(line)
    print(f'shot {folder.name}: {len(seen["shots"])} widths · {seen["links"]["checked"]} links · {len(lines)} errors · {seen["browser"]}')
    return ERRORS if lines else CLEAN


def _capture_locale(args, binding, folder):
    """Accept-Language of a capture: --locale, else the configuration's, else the project's, else en-US."""
    if args.locale:
        return args.locale
    if binding.capture_locale:
        return binding.capture_locale
    try:
        locale = json.loads((folder / 'src' / 'project.json').read_text(encoding='utf-8')).get('locale')
    except (OSError, json.JSONDecodeError, AttributeError):
        locale = None
    return locale if isinstance(locale, str) and wf_binding.LOCALE.fullmatch(locale) else 'en-US'


def capture(args, binding):
    """Photograph and outline one public page for a clone draft, with the command the configuration names."""
    command = binding.commands.get('capture')
    if not command:
        print('capture: no capture command bound · ask the person for a screenshot of the page instead')
        return FAILED
    if not re.fullmatch(r'https?://[^\s/?#]+[^\s]*', args.url):
        print('refused: capture takes one http or https address', file=sys.stderr)
        return USAGE
    if args.locale and not wf_binding.LOCALE.fullmatch(args.locale):
        print('refused: --locale takes a language tag such as en-US', file=sys.stderr)
        return USAGE
    folder = binding.project(args.project)
    out = binding.work(folder, 'capture')
    out.mkdir(parents=True, exist_ok=True)
    report = out / 'outline.json'
    report.unlink(missing_ok=True)         # an outline left from an earlier capture must not be read as this one
    places = {'{script}': str(SCRIPTS / 'capture.mjs'), '{url}': args.url, '{out}': str(out)}
    extra = ['--locale', _capture_locale(args, binding, folder)] + (['--require-proxy', 'true'] if binding.require_proxy else [])
    try:
        done = subprocess.run(_argv(command, places, binding, *extra), capture_output=True, text=True, timeout=CAPTURE_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f'failed: the capture command could not run: {error}', file=sys.stderr)
        return FAILED
    said = (done.stderr or done.stdout).strip().splitlines()
    if done.returncode == USAGE:
        print(said[-1] if said else 'refused: the address was refused', file=sys.stderr)
        return USAGE
    if done.returncode == NOT_OPENED:
        print((said[-1] if said else 'not opened') + ' · ask the person for a screenshot of the page instead')
        return ERRORS
    try:
        seen = json.loads(report.read_text(encoding='utf-8')) if done.returncode == CLEAN else None
    except (OSError, json.JSONDecodeError):
        seen = None
    if seen is None:
        print(f'failed: the capture command gave no outline (exit {done.returncode}): {" ".join(said)[:200]}', file=sys.stderr)
        return FAILED
    print(report)
    print('\n'.join(wf_clone.describe(seen, out)))
    signals = [name for name, on in seen['signals'].items() if on]
    print(f'capture {folder.name}: {len(seen["views"])} widths · status {seen["status"]} · {seen["blocked_count"]} requests blocked'
          + (f' · signals: {", ".join(signals)}' if signals else '') + f' · {seen["browser"]}')
    return CLEAN


def clone_check(args, binding):
    """List the captured page's changing content found again in src/: a clone keeps chrome labels, not content."""
    folder = binding.project(args.project)
    outline, src = binding.work(folder, 'capture') / 'outline.json', folder / 'src'
    if not src.is_dir():
        raise wf_binding.Refused(f'{folder} has no src folder')
    if not outline.is_file():       # a screenshot clone, or a draft whose capture was deleted: nothing to compare, not an error
        print(f'clone-check {folder.name}: no capture to compare ({outline} is not a file) · 0 warnings'
              ' · a screenshot clone is compared by eye')
        return CLEAN
    texts, warnings = wf_clone.check(json.loads(outline.read_text(encoding='utf-8')), folder)
    for line in warnings:
        print(line)
    print(f'clone-check {folder.name}: {len(texts)} content texts on the page · {len(warnings)} warnings'
          + (' · replace each with an invented value or say in the report why it stays' if warnings else ''))
    return CLEAN


def parser():
    p = argparse.ArgumentParser(prog='wireframe', description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('doctor', help='check the configuration, Pillow, the fonts, the folders and the browser commands').set_defaults(run=doctor)
    sub.add_parser('formats', help='list the formats and their status').set_defaults(run=formats)
    s = sub.add_parser('init', help='copy the starter of the formats asked for into a new project folder')
    s.add_argument('project')
    s.add_argument('--format', required=True, help='format names, comma-separated')
    s.add_argument('--canvas', default=DEFAULT_PROFILE, choices=sorted(PROFILES),
                   help=f'canvas profile of the project (default {DEFAULT_PROFILE}); a phone profile starts from the phone starter')
    s.set_defaults(run=init)
    s = sub.add_parser('drop', help='move starter screens the brief does not use from src/screens/ to the work folder\'s dropped/')
    s.add_argument('project')
    s.add_argument('screens', nargs='+', help='screen ids')
    s.set_defaults(run=drop)
    s = sub.add_parser('measure', help='measure a text the way the engine does')
    s.add_argument('text')
    s.add_argument('--size', type=float, required=True)
    s.add_argument('--bold', action='store_true')
    s.add_argument('--mono', action='store_true')
    s.set_defaults(run=measure)
    s = sub.add_parser('build', help='build and check every frame and every item')
    s.add_argument('project')
    s.set_defaults(run=build)
    s = sub.add_parser('png', help='write PNGs to look at: every frame, the tree of the treemap and sitemap formats, each diagram of the flow format')
    s.add_argument('project')
    s.add_argument('--only', help='frame ids, comma-separated')
    s.add_argument('--sheet', action='store_true', help='also write one contact sheet')
    s.add_argument('--map', action='store_true', help='also write each map of the wireflow format')
    s.set_defaults(run=png)
    s = sub.add_parser('facts', help='print the fact table for the pair note')
    s.add_argument('project')
    s.set_defaults(run=facts)
    s = sub.add_parser('publish', help='assemble the single HTML file')
    s.add_argument('project')
    s.add_argument('--review', action='store_true', help='also write the file into the project folder')
    s.set_defaults(run=publish)
    s = sub.add_parser('check', help='inspect a published file')
    s.add_argument('--html', required=True, help='the file to inspect: absolute, relative to the current folder, or relative to the work or output root')
    s.set_defaults(run=check)
    s = sub.add_parser('shot', help='open the preview in the browser the configuration names: screenshots, console, overflow, links')
    s.add_argument('project')
    s.add_argument('--width', default='1024,1280,1440', help='window widths, comma-separated (default 1024,1280,1440)')
    s.add_argument('--hash', default='', help='the page to photograph, as "#route" (default the first page)')
    s.set_defaults(run=shot)
    s = sub.add_parser('capture', help='photograph and outline one public page for a clone draft, through the command the configuration names')
    s.add_argument('project')
    s.add_argument('url', help='the http or https address of the page')
    s.add_argument('--locale', help='Accept-Language of the capture, such as en-US (default: the configuration\'s '
                                    'capture_locale, else the project\'s locale, else en-US)')
    s.set_defaults(run=capture)
    s = sub.add_parser('clone-check', help="list the captured page's changing content (names, numbers, dates, headlines) found again in src/")
    s.add_argument('project')
    s.set_defaults(run=clone_check)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return args.run(args, wf_binding.load())
    except wf_binding.Refused as refusal:
        print(f'refused: {refusal}', file=sys.stderr)
        return USAGE
    except (OSError, wf_fonts.FontError) as failure:
        print(f'failed: {failure}', file=sys.stderr)
        return FAILED


if __name__ == '__main__':
    sys.exit(main())
