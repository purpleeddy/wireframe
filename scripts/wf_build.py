"""Build: every screen of a project becomes a checked frame.

A frame is the SVG, its numbered elements and what it says. Each screen is rendered
twice from its sources and the two results are compared, because the document shows one
frame in several places and they must be the same bytes.
"""
import hashlib
import json

import wf_canvas
import wf_checks
import wf_diagram
import wf_formats
import wf_items
import wf_layout
import wf_rules
import wf_scenarios
import wf_spec
from wf_checks import Problem
from wf_tokens import ASSETS

READING_BAND = 24       # elements whose tops fall in the same band are numbered left to right
FULL = '~full'          # what the id of a full-length render adds to its screen's id


class Render:
    """One picture of a screen: its SVG, the hash it is stored under, its size and its elements."""

    def __init__(self, title, strip, elements, canvas, under=None, panel=None):
        self.top, self.height = strip[1], canvas.height + strip[1]      # the caption strip sits above the canvas
        self.elements = elements
        if under is not None and canvas.p.touches:      # a panel that crosses the screen under it must not slice a line of its text
            under.ops = wf_canvas.uncut(under.ops, panel, canvas.height)
        self.svg = wf_canvas.to_svg(canvas, title, strip, under, panel)
        self.sha = hashlib.sha256(self.svg.encode('utf-8')).hexdigest()
        self._layers = (canvas, strip, under, panel)

    def image(self, scale=1.5):
        return wf_canvas.to_image(*self._layers, k=scale)


class Frame(Render):
    """A screen as the document shows it: the view the glass gives, and for a screen that
    scrolls its full length as `full`. Elements are numbered once over the whole screen, so
    a number means the same element on both."""

    def __init__(self, screen, drawing, strip, long_strip=None):
        view, top = drawing.view, strip[1]
        self.canvas, self.width, self.touch = view.p.name, view.p.width, view.p.touches
        self.id, self.title, self.mode = screen['id'], screen['title'], screen['mode']
        self.purpose, self.state_of, self.base = screen['purpose'], screen.get('state_of'), screen.get('base')
        self.draft = screen.get('draft')        # why the screen is not wired in yet, when it says so
        self.pair, self.only = [], None         # the same screen on the project's other canvases; the one canvas it exists on
        self.zones = [{k: z[k] for k in ('key', 'title', 'why')} for z in screen['zones']]
        self.links, self.hidden = screen['links'], screen['hide']
        self.off = screen['off']        # the links that exist on another canvas only: label -> that canvas
        self.back, self.dismisses = drawing.whole.back, drawing.whole.dismisses
        self.touched = [hit[:4] for hit in view.hits]       # x0, y0, x1, y1 of whatever can be touched in view, in canvas units
        self.full, elements = None, _number(view.elements, top)
        self.drawn = elements           # every element of the screen, in view or not
        if drawing.whole is not view:   # the content is longer than the view
            below = {e['key'] for e in drawing.whole.elements}
            over = [e for e in view.elements if e['key'] not in below]      # what lies over the page, such as a toast
            self.drawn = _number(drawing.whole.elements + over, top)
            numbers = {e['key']: e['n'] for e in self.drawn}
            elements = sorted((dict(e, n=numbers[e['key']]) for e in elements), key=lambda e: e['n'])
        if drawing.full is not None:
            down = long_strip[1] - top      # the two strips can differ in height
            moved = [dict(e, box=[e['box'][0], round(e['box'][1] + down, 1), *e['box'][2:]]) for e in self.drawn]
            self.full = Render(f'{self.id}{FULL} · {self.title}', long_strip, moved, drawing.full)
            self.full.fold = round(drawing.fold + long_strip[1], 1)
        self.copy = (drawing.full or view).copy
        super().__init__(f'{self.id} · {self.title}', strip, elements, view, drawing.under, drawing.panel)


class Build:
    def __init__(self, project, strings):
        self.project, self.strings = project, strings
        self.frames, self.problems = [], list(project.problems)
        self.elsewhere = {}       # the screens no canvas of the project draws: id -> the canvas each exists on
        self.scenarios = {}       # the scenarios that passed their check
        self.maps = {}            # the laid-out maps of the wireflow format, by id
        self.items = None         # the checked items of the fact formats
        self.trees = {}           # the laid-out trees of the treemap and sitemap formats, by format
        self.diagrams = {}        # the checked diagrams of flows.json, by id
        self.flows = {}           # the laid-out diagrams of the flow format, by id
        self.notice = ''          # what the caption strip says about invented data
        self.document = None      # what the shell reads; set once the frames are built

    def add(self, problems):
        """Keep each message once: a container that is measured twice reports twice."""
        seen = {p.line() for p in self.problems}
        for problem in problems:
            if problem.line() not in seen:
                seen.add(problem.line())
                self.problems.append(problem)

    @property
    def errors(self):
        return [p for p in self.problems if p.level == wf_checks.ERROR]

    @property
    def warnings(self):
        return [p for p in self.problems if p.level == wf_checks.WARN]

    def report(self):
        """The build record: counts, frame hashes and every problem as one line."""
        meta, frames = self.project.meta, self.frames
        used = {e['ref'] for f in frames for e in f.drawn}
        drawn = {(f.id, label) for f in frames for e in f.drawn for label in e['links']}
        return dict(
            project=self.project.name, title=meta.get('title'), locale=meta.get('locale'), date=meta.get('date'),
            data=meta.get('data'), formats=meta.get('formats'),
            counts=dict(screens=len(self.project.screens), left_out=len(self.elsewhere), frames=len(frames),
                        full_length=sum(1 for f in frames if f.full),
                        elements=sum(len(f.drawn) for f in frames),
                        refs=len(self.project.refs), refs_used=len(used & set(self.project.refs)),
                        links_drawn=len(drawn), links_hidden=sum(len(f.hidden) for f in frames),
                        scenarios=len(self.scenarios), items=len(self.items.items), diagrams=len(self.diagrams),
                        errors=len(self.errors), warnings=len(self.warnings)),
            frames={name: dict(mode=f.mode, canvas=f.canvas, width=f.width, height=render.height, strip=render.top, sha256=render.sha,
                               elements=len(render.elements))
                    for name, f, render in renders(frames)},
            maps={name: laid.record for name, laid in self.maps.items()},
            trees={name: laid.record for name, laid in self.trees.items()},
            flows={name: laid.record for name, laid in self.flows.items()},
            left_out=self.elsewhere, problems=[p.record() for p in self.problems])


def renders(frames):
    """(name, frame, render) of every picture: each frame, its full length, then the same
    for the frame's other canvases, named `<id>@<canvas>`."""
    for first in frames:
        for name, frame in [(first.id, first)] + [(f'{first.id}@{other.canvas}', other) for other in first.pair]:
            yield name, frame, frame
            if frame.full:
                yield name + FULL, frame, frame.full


def strings_for(locale):
    return json.loads((ASSETS / 'locale' / f'{locale}.json').read_text(encoding='utf-8'))


def _number(elements, top):
    """Number elements in reading order and move their boxes below the caption strip."""
    ordered = sorted(elements, key=lambda e: (round(e['box'][1] / READING_BAND), e['box'][0]))
    return [dict(e, n=n, box=[e['box'][0], round(e['box'][1] + top, 1), e['box'][2], e['box'][3]])
            for n, e in enumerate(ordered, 1)]


def _render(project, sid, notice):
    """One pass from sources to a Frame, with the problems met; the frame is None on a spec error."""
    screen, problems = wf_spec.resolve(project, sid)
    base = None
    if screen['surface'] != 'page':     # a sheet, a dialog or a state of one: drawn over the screen it opens from
        base, base_problems = wf_spec.resolve(project, screen['base'], screen['world'])
        if any(p.level == wf_checks.ERROR for p in base_problems):
            problems.append(Problem('spec', sid, 'base', f'the screen it opens over ({base["id"]}) has errors under '
                                    f'this {screen["surface"]}\'s world', 'build the base screen clean first'))
    if any(p.level == wf_checks.ERROR for p in problems):
        return None, problems
    problems += wf_checks.uneven_panels(sid, screen['content'])
    profile = wf_spec.canvas_of(project, sid)
    screen['links'] = [dict(link, gesture=link.get('gesture', 'tap'), transition=wf_spec.transition(project, sid, link))
                       for link in screen['links']]
    drawing = wf_layout.draw(screen, profile, base)
    for canvas in (drawing.view, drawing.whole) if screen.get('off') else ():
        for element in canvas.elements:     # an element performs only the links its canvas declares
            element['links'] = [label for label in element['links'] if label not in screen['off']]
    problems += drawing.problems
    if any(p.level == wf_checks.ERROR and p.kind == 'spec' for p in problems):
        return None, problems           # the zones could not be laid out
    if profile.touches:
        problems += wf_checks.touch_targets(drawing.whole)
    if screen.get('keyboard'):
        problems += wf_checks.keyboard_focus(drawing)
    if drawing.full is not None:
        problems += wf_checks.below_fold(drawing)
    strips = [wf_canvas.caption_strip(profile, notice, f'{name} · {screen["title"]}')
              for name in [sid] + ([sid + FULL] if drawing.full is not None else [])]
    return Frame(screen, drawing, *strips), problems


def _depends_on(project, sid):
    """The screen itself, then every screen it derives from or opens over."""
    chain = [sid]
    for at in chain:
        spec = project.screens[at]
        chain += [dep for dep in (spec.get('state_of'), spec.get('base')) if dep in project.screens and dep not in chain]
    return chain


def _order(project):
    """Screen ids with the screens they depend on first, so a screen that cannot be drawn
    stops the ones built on it before they repeat its problem."""
    out = []
    for sid in project.screens:
        out += [dep for dep in reversed(_depends_on(project, sid)) if dep not in out]
    return out


def _pass(project, out, notice):
    """Every screen that exists on the project's current canvas as a checked frame, and what
    is checked canvas by canvas: references, actions, the ways between screens."""
    strings = out.strings
    here = [sid for sid in project.screens if wf_spec.only(project, sid) in (None, project.canvas)]
    stopped = {p.screen for p in project.problems if p.level == wf_checks.ERROR}
    for sid in _order(project):
        if sid not in here:
            continue
        if stopped & set(_depends_on(project, sid)):
            stopped.add(sid)    # the cause is already listed once; drawing this screen would only repeat it
            continue
        frame, problems = _render(project, sid, notice)
        out.add(problems)
        if frame is None:
            stopped.add(sid)
            continue
        again, _ = _render(project, sid, notice)
        if again is None or again.svg != frame.svg or (again.full and again.full.svg) != (frame.full and frame.full.svg):
            out.add([Problem('non_deterministic_render', sid, 'frame', 'two renders of the same sources differ')])
        out.add(wf_checks.actions(frame) + wf_checks.lint_frame(frame, strings['lint']))
        out.frames.append(frame)
    out.frames.sort(key=lambda frame: list(project.screens).index(frame.id))
    elsewhere = {sid: wf_spec.only(project, sid) for sid in project.screens if sid not in here}
    spared = set().union(*(wf_spec.carried(project, sid) for sid in elsewhere))      # what a screen left out here would draw
    out.add(wf_checks.references(project, out.frames, len(out.frames) == len(here), elsewhere, spared)
            + wf_checks.lint_refs(project, strings['lint']))
    by_id = {frame.id: frame for frame in out.frames}
    out.add(wf_checks.ways(project, by_id, wf_spec.place, wf_spec.family, wf_spec.entries(project)))


ONE_CANVAS_IS_ENOUGH = ('unused_ref',)      # a reference that one canvas does not draw is used when another draws it


def _pair(out, passes):
    """One build from the passes of a project drawn on several canvases. A screen's frame is
    the one of the first canvas it exists on, with the others beside it. A problem met on
    every canvas is listed once; one met on some names its canvas."""
    names = out.project.canvases
    lines = [{p.line() for p in one.problems} for one in passes]
    for name, one in zip(names, passes):
        for p in one.problems:
            if all(p.line() in other for other in lines):
                out.add([p])
            elif p.kind not in ONE_CANVAS_IS_ENOUGH:
                out.add([Problem(p.kind, f'{p.screen} @ {name}', p.where, p.detail, p.fix, p.level)])
    frames = [{frame.id: frame for frame in one.frames} for one in passes]
    for sid in out.project.screens:
        first, *others = [found[sid] for found in frames if sid in found] or [None]
        if first is None:
            continue
        first.pair, first.only = others, wf_spec.only(out.project, sid)
        numbers = {element['key']: element['n'] for element in first.drawn}
        for other in others:        # a number names the same element on every canvas
            spare = iter(range(len(numbers) + 1, len(numbers) + len(other.drawn) + 2))
            fresh = {element['key']: next(spare) for element in other.drawn if element['key'] not in numbers}
            for listed in (other.elements, other.drawn, other.full.elements if other.full else []):
                for element in listed:
                    element['n'] = numbers.get(element['key']) or fresh[element['key']]
        out.frames.append(first)


def build(project):
    strings = strings_for(project.meta['locale'] if project.meta.get('locale') in wf_spec.LOCALES else 'en')
    out = Build(project, strings)
    notice = out.notice = strings['caption']['fictional'] if project.meta.get('data') == 'fictional' else ''
    if len(project.canvases) < 2:
        _pass(project, out, notice)
    else:
        passes = []
        for name in project.canvases:       # each screen is built once per canvas, with the checks of that canvas
            project.canvas = name
            passes.append(Build(project, strings))
            passes[-1].problems = []
            _pass(project, passes[-1], notice)
        project.canvas = project.canvases[0]
        _pair(out, passes)
    out.elsewhere = {sid: there for sid in project.screens for there in [wf_spec.only(project, sid)] if there not in (None, *project.canvases)}
    by_id = {frame.id: frame for frame in out.frames}       # what the document shows is checked once
    found, out.scenarios = wf_scenarios.check(project, by_id)
    out.items = wf_items.Items(project)
    out.add(out.items.problems + wf_items.lint(out.items.items, strings['lint']))
    out.diagrams, unfit = wf_diagram.check(project)
    out.add(unfit + wf_diagram.lint(out.diagrams, strings['lint']))
    out.add(found + wf_rules.check(project, by_id, [*wf_items.texts(out.items.items), *wf_diagram.texts(out.diagrams)]))
    out.document, outline_problems = wf_formats.document(out)
    out.add(outline_problems)
    return out
