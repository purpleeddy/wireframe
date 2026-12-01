"""Scenarios: one task as a path through the screens.

`src/scenarios.json` maps an id to a scenario. Each step names a screen and the declared
link taken from it to the next step. The check follows every link, so a walkthrough can
only show a path that the screens themselves declare and draw.
"""
import wf_spec
from wf_checks import SLUG, Problem, filled, quote
from wf_tokens import PROFILES

FILE = 'scenarios.json'
KEYS = ('title', 'goal', 'acceptance', 'steps', 'on')
ELSEWHERE = 'mark the scenario "on": "{canvas}" when the task belongs to that canvas, or take a way that every canvas has'
STEP_KEYS = ('screen', 'link', 'note')


def _shape(sid, raw, bad):
    """The steps of a well-formed scenario, or None after the complaints."""
    if not isinstance(sid, str) or not SLUG.match(sid):
        bad('spec', '', 'the id is not a slug', 'use lower-case letters, digits and hyphens: the id is part of links')
    if not isinstance(raw, dict):
        bad('spec', '', 'not an object', 'write {"title": …, "goal": …, "acceptance": …, "steps": […]}')
        return None
    for key in sorted(set(raw) - set(KEYS)):
        bad('spec', '', f'unknown property "{key}"', f'use {list(KEYS)}')
    for key in KEYS[:3]:
        if not filled(raw.get(key)):
            bad('spec', f' › {key}', 'missing', 'write it as one sentence')
    if raw.get('on') is not None and raw['on'] not in PROFILES:
        bad('spec', ' › on', f'{raw["on"]!r}', f'name the one canvas the task is walked on: {", ".join(sorted(PROFILES))}')
    steps = raw.get('steps')
    if not isinstance(steps, list) or len(steps) < 2:
        bad('spec', ' › steps', 'needs two steps or more', 'write [{"screen": …, "link": …}, …, {"screen": …}]')
        return None
    for i, step in enumerate(steps):
        at = f' › step {i + 1}'
        if not isinstance(step, dict) or not filled(step.get('screen')):
            bad('spec', at, 'needs "screen"', 'write {"screen": "<screen id>", "link": "<label of the link taken>"}')
            return None
        for key in sorted(set(step) - set(STEP_KEYS)):
            bad('spec', at, f'unknown property "{key}"', f'use {list(STEP_KEYS)}')
        for key in STEP_KEYS[1:]:
            if key in step and not filled(step[key]):
                bad('spec', at, f'"{key}" is not text', 'write it as one line, or leave it out')
                return None
    return steps


def _page(project, sid):
    """The page a screen belongs to: a state or a view is its base screen, a sheet the page under it."""
    seen = set()
    while sid in project.screens and sid not in seen:
        seen.add(sid)
        parent = project.screens[sid].get('base') or project.screens[sid].get('state_of')
        if parent is None:
            break
        sid = parent
    return sid


def _move(project, frames, here, there):
    """What kind of move a step is; the shell has one sentence per kind."""
    if wf_spec.family(project, here) == wf_spec.family(project, there):
        return 'same'
    surface = wf_spec.place(project, there)[0]
    if surface != 'page':
        return surface          # a sheet or a dialog opens
    return 'same' if _page(project, here) == _page(project, there) else 'page'


def _edges(project, frames, steps, bad, canvas):
    """Follow each step's link to the next step on the canvas the task is walked on. Returns
    the steps as the shell shows them, or None when a step names a screen that did not build."""
    out, built = [], True
    for i, step in enumerate(steps):
        at, here = f' › step {i + 1}', step['screen']
        if here not in project.screens:
            bad('scenario_edge', at, f'{quote(here)} is not a screen', f'use one of {", ".join(sorted(project.screens))}')
            continue
        lives = wf_spec.only(project, here)
        if lives not in (None, canvas):         # a gap the scenario did not say it has: the path breaks here
            bad('scenario_edge', at, f'{quote(here)} exists on {lives} only, and the task is walked on {canvas}', ELSEWHERE.format(canvas=lives))
            continue
        out.append(dict(screen=here, link=step.get('link'), note=step.get('note', ''), move=None))
        if here not in frames:          # the screen's own errors are listed; this step cannot be followed
            built = False
        elif i == len(steps) - 1:
            if 'link' in step:
                bad('spec', at, 'the last step takes a link', 'remove "link", or add the step it leads to')
        elif steps[i + 1]['screen'] in project.screens:
            out[-1]['move'] = _edge(project, frames, frames[here], step.get('link'), steps[i + 1]['screen'], at, bad)
    return out if built else None


def _edge(project, frames, frame, label, target, at, bad):
    """Check one link; returns the kind of move when it holds."""
    targets = {link['label']: link['target'] for link in frame.links}
    there = ' or '.join(quote(name) for name, to in targets.items() if to == target and name not in frame.hidden)
    nothing = f'no link drawn on {quote(frame.id)} leads to {quote(target)}: change a step, or declare and draw the link'
    if label in frame.off:
        bad('scenario_edge', at, f'link {quote(label)} exists on {frame.off[label]} only', ELSEWHERE.format(canvas=frame.off[label]))
    elif label is None:
        bad('scenario_edge', at, f'names no link to the next step {quote(target)}', f'add "link": {there}' if there else nothing)
    elif label not in targets:
        bad('scenario_edge', at, f'{quote(label)} is not a link that {quote(frame.id)} declares',
            f'use one of {", ".join(quote(name) for name in targets) or "none: the screen declares no link"}')
    elif label in frame.hidden:
        bad('scenario_edge', at, f'link {quote(label)} is hidden on {quote(frame.id)} ({frame.hidden[label]})',
            'take the step from a screen that draws the link')
    elif targets[label] != target:
        bad('scenario_edge', at, f'link {quote(label)} leads to {quote(targets[label])}, not to the next step '
            f'{quote(target)}', f'take {there}' if there else nothing)
    elif target in frames:
        return _move(project, frames, frame.id, target)
    return None


def away(project, sid):
    """The canvas a scenario is marked for, when the document does not walk that one. A
    document walks its first canvas."""
    raw = project.scenarios.get(sid)
    there = raw.get('on') if isinstance(raw, dict) else None
    return there if there in PROFILES and there != project.canvases[0] else None


def check(project, frames):
    """Every scenario's problems, and the scenarios that hold: id -> title, goal, acceptance
    and steps of {screen, link, note, move}. `frames` maps a screen id to its built frame.
    A scenario marked for a canvas the document does not walk is read for its shape and
    left out: its path is checked where that canvas is built."""
    problems, sound = [], {}
    for sid, raw in project.scenarios.items():
        found = []

        def bad(kind, subject, detail, fix):
            found.append(Problem(kind, FILE, f'scenario {quote(sid)}{subject}', detail, fix))

        steps = _shape(sid, raw, bad)
        steps = _edges(project, frames, steps, bad, project.canvases[0]) if steps and not away(project, sid) else None
        if steps and not found:
            sound[sid] = dict(title=raw['title'], goal=raw['goal'], acceptance=raw['acceptance'], steps=steps)
        problems += found
    return problems, sound
