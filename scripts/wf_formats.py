"""Formats: what each one needs from the project's outline, and the data the shell reads.

A format builder checks its part of the outline against the frames that were built and
returns it in the shape its page kit expects. `document` then gathers everything one
HTML file carries. Where a source lives (`location`, `lines`) is never copied into it.
"""
import wf_catalog
import wf_diagram
import wf_scenarios
import wf_sitemap
import wf_treemap
import wf_wireflow
from wf_checks import SLUG, Problem, quote
from wf_tokens import PROFILES


UNPLACED_NAMED = 5      # ids the unplaced_screen and unplaced_item warnings spell out


class _Outline:
    """One format's outline being read: collects complaints with the path they concern."""

    def __init__(self, name, build):
        self.name, self.frames, self.problems = name, {f.id: f for f in build.frames}, []
        self.unbuilt = set(build.project.screens) - set(self.frames)
        self.passed = 0         # screens passed over because they did not build

    def bad(self, path, detail, fix):
        self.problems.append(Problem('spec', 'project.json', f'outline.{self.name}{path}', detail, fix))

    def keys(self, obj, path, allowed):
        for key in sorted(set(obj) - set(allowed)):
            self.bad(path, f'unknown property "{key}"', f'use one of {sorted(allowed)}')

    def screen(self, value, path):
        """A screen id that names a built frame, or None after a complaint."""
        if isinstance(value, str) and value in self.frames:
            return value
        if isinstance(value, str) and value in self.unbuilt:
            self.passed += 1    # its own errors are listed; the outline is not what is wrong
            return None
        self.bad(path, f'{value!r} is not a built screen', 'use the id of a screen that builds without errors')
        return None

    def text(self, obj, key, path, required=False):
        value = obj.get(key, '')
        if not isinstance(value, str) or (required and not value.strip()):
            self.bad(f'{path}.{key}', 'missing' if required else 'not text', 'write it as one short line')
            return ''
        return value


def touches(build):
    """A touch document: its frames are tall and read at their own size, so its pages set them in rows."""
    return PROFILES[build.project.canvases[0]].touches


def screens(raw, build):
    """Groups in use order. On a pointer document a group holds boards, an optional strip
    under a board and folded detail screens. On a touch document a board is a row: its
    screen, then the other frames of that screen, each frame once and none folded away."""
    out = _Outline('screens', build)
    out.keys(raw, '', ('intro', 'groups'))
    groups, seen, touch, shown = [], set(), touches(build), []
    if not isinstance(raw.get('groups'), list) or not raw['groups']:
        out.bad('.groups', 'missing', 'list one group or more, each with its boards')
    for g, group in enumerate(raw.get('groups') or []):
        path = f'.groups[{g}]'
        if not isinstance(group, dict):
            out.bad(path, 'not an object', 'write {"id": …, "title": …, "boards": […]}')
            continue
        out.keys(group, path, ('id', 'title', 'note', 'boards', 'details'))
        gid = group.get('id')
        if not isinstance(gid, str) or not SLUG.match(gid) or gid in seen:
            out.bad(f'{path}.id', f'{gid!r} is not a unique slug', 'use lower-case letters, digits and hyphens')
            continue
        seen.add(gid)
        boards = []
        for b, board in enumerate(group.get('boards') or []):
            bpath = f'{path}.boards[{b}]'
            if not isinstance(board, dict):
                out.bad(bpath, 'not an object', 'write {"screen": …, "caption": …}')
                continue
            out.keys(board, bpath, ('screen', 'caption', 'strip', 'row') + (('label', 'note') if touch else ()))
            if touch and 'strip' in board:
                out.bad(f'{bpath}.strip', 'a touch document draws no strip', 'list the frames under "row": they stand beside the screen at reading size')
            if not touch and 'row' in board:
                out.bad(f'{bpath}.row', 'a pointer document draws no row', 'compare views of the screen in a "strip", or list the screens under "details"')
            sid = out.screen(board.get('screen'), f'{bpath}.screen')
            if sid and touch:
                cells = _cells(out, board.get('row', []), f'{bpath}.row')
                boards.append(dict(screen=sid, caption=out.text(board, 'caption', bpath), label=out.text(board, 'label', bpath),
                                   note=out.text(board, 'note', bpath), row=cells))
                shown += [(sid, f'{bpath}.screen')] + [(cell['screen'], f'{bpath}.row') for cell in cells]
            elif sid:
                entry = dict(screen=sid, caption=out.text(board, 'caption', bpath))
                strip = _strip(out, board.get('strip'), f'{bpath}.strip')
                boards.append(dict(entry, strip=strip) if strip else entry)
        if not boards and not out.passed:
            out.bad(f'{path}.boards', 'no board', 'a group shows one screen at least')
        details = group.get('details', [])
        if not isinstance(details, list):
            out.bad(f'{path}.details', 'not a list', 'list screen ids')
            details = []
        if touch and details:
            out.bad(f'{path}.details', 'a touch document folds no screen away', 'put each screen in the "row" of the board it belongs to')
            details = []
        details = [sid for i, sid in enumerate(details) if out.screen(sid, f'{path}.details[{i}]')]
        groups.append(dict(id=gid, title=out.text(group, 'title', path, required=True),
                           note=out.text(group, 'note', path), boards=boards, details=details))
    for i, (sid, path) in enumerate(shown):
        if sid in [other for other, _ in shown[:i]]:
            out.bad(path, f'{sid!r} is shown twice', 'a row shows each frame once: keep it in one row')
    return dict(intro=out.text(raw, 'intro', ''), groups=groups), out.problems


def _cells(out, raw, path, labelled=False):
    """The cells of a strip or a row: a screen, its label and a line about it."""
    if not isinstance(raw, list):
        out.bad(path, 'not a list', 'write [{"screen": …, "label": …, "note": …}, …]')
        return []
    cells = []
    for i, cell in enumerate(raw):
        cpath = f'{path}[{i}]'
        if not isinstance(cell, dict):
            out.bad(cpath, 'not an object', 'write {"screen": …, "label": …}')
            continue
        out.keys(cell, cpath, ('screen', 'label', 'note'))
        sid = out.screen(cell.get('screen'), f'{cpath}.screen')
        if sid:
            cells.append(dict(screen=sid, label=out.text(cell, 'label', cpath, required=labelled),
                              note=out.text(cell, 'note', cpath)))
    return cells


def _strip(out, raw, path):
    if raw is None:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get('cells'), list) or len(raw['cells']) < 2:
        out.bad(path, 'needs "label" and two cells or more', 'a strip compares views of one thing; drop it for a single view')
        return None
    out.keys(raw, path, ('label', 'cells'))
    return dict(label=out.text(raw, 'label', path, required=True), cells=_cells(out, raw['cells'], f'{path}.cells', True))


def board(raw, build):
    """The listed screens, each as a full board with its zone notes."""
    out = _Outline('board', build)
    out.keys(raw, '', ('intro', 'screens'))
    listed = raw.get('screens')
    if not isinstance(listed, list) or not listed:
        out.bad('.screens', 'missing', 'list the id of each screen to show')
        listed = []
    kept = [sid for i, sid in enumerate(listed) if out.screen(sid, f'.screens[{i}]')]
    return dict(intro=out.text(raw, 'intro', ''), screens=kept), out.problems


def walkthrough(raw, build):
    """The listed scenarios in the order of the picker. A scenario that failed its check is
    left out: wf_scenarios has listed why."""
    out = _Outline('walkthrough', build)
    out.keys(raw, '', ('intro', 'scenarios'))
    listed = raw.get('scenarios')
    if not isinstance(listed, list) or not listed:
        out.bad('.scenarios', 'missing', 'list the id of each scenario to show')
        listed = []
    shown = []
    for i, sid in enumerate(listed):
        if not isinstance(sid, str) or sid not in build.project.scenarios:
            out.bad(f'.scenarios[{i}]', f'{sid!r} is not a scenario',
                    f'use one of {", ".join(sorted(build.project.scenarios)) or "none: scenarios.json has no scenario"}')
        elif sid in listed[:i]:
            out.bad(f'.scenarios[{i}]', f'{sid!r} is listed twice', 'list each scenario once')
        elif sid in build.scenarios:
            shown.append(dict(id=sid, **build.scenarios[sid]))
    if listed and not shown and all(isinstance(sid, str) and wf_scenarios.away(build.project, sid) for sid in listed):
        out.bad('.scenarios', f'every scenario listed belongs to another canvas than {build.project.canvases[0]}',
                'list a task this canvas has, or take "walkthrough" out of "formats"')
        return None, out.problems
    return dict(intro=out.text(raw, 'intro', ''), scenarios=shown), out.problems


def wireflow(raw, build):
    """The maps of the outline, laid out. The layouts stay with the build for a raster."""
    out = _Outline('wireflow', build)
    data, build.maps = wf_wireflow.read(out, raw, build)
    return data, out.problems


def treemap(raw, build):
    """The tree of the outline, laid out. The layout stays with the build for a raster."""
    out = _Outline('treemap', build)
    data, laid = wf_treemap.read(out, raw, build)
    build.trees.update({wf_treemap.NAME: laid} if laid else {})
    return data, out.problems


def sitemap(raw, build):
    """The outline of the product, laid out. The layout stays with the build for a raster."""
    out = _Outline('sitemap', build)
    data, laid = wf_sitemap.read(out, raw, build)
    build.trees.update({wf_sitemap.NAME: laid} if laid else {})
    return data, out.problems


def flow(raw, build):
    """The diagrams of the outline, laid out. The layouts stay with the build for a raster."""
    out = _Outline('flow', build)
    data, build.flows = wf_diagram.read(out, raw, build)
    return data, out.problems


def catalog(raw, build):
    """The tabs of the outline with their rows, and the columns and filters the rows can fill."""
    out = _Outline('catalog', build)
    return wf_catalog.read(out, raw, build), out.problems


BUILDERS = {'screens': screens, 'board': board, 'walkthrough': walkthrough, 'wireflow': wireflow, 'sitemap': sitemap,
            'treemap': treemap, 'catalog': catalog, 'flow': flow}


def _appearance(outline):
    """Screen ids in the order the outline shows them."""
    order = []
    for group in outline.get('screens', {}).get('groups', []):
        for entry in group['boards']:
            order.append(entry['screen'])
            order += [cell['screen'] for cell in entry.get('strip', {}).get('cells', []) + entry.get('row', [])]
        order += group['details']
    order += outline.get('board', {}).get('screens', [])
    order += [node['screen'] for flow in outline.get('wireflow', {}).get('maps', []) for node in flow['nodes']]
    order += [node['screen'] for node in outline.get('sitemap', {}).get('nodes', {}).values() if node['screen']]
    return order + [step['screen'] for scenario in outline.get('walkthrough', {}).get('scenarios', [])
                    for step in scenario['steps']]


def _named(ids):
    """The first ids of a list, and how many more there are."""
    more = f' and {len(ids) - UNPLACED_NAMED} more' if len(ids) > UNPLACED_NAMED else ''
    return f'{", ".join(ids[:UNPLACED_NAMED])}{more}'


def _items(outline, build):
    """The items a document carries, each with the line that says what it rests on, and a
    warning for the ones no format shows. An item is shown as a node of the tree, as a row
    of the catalog, or as the tab or group a row stands under."""
    found, project = build.items, build.project
    shown = {node['id'] for node in outline.get('treemap', {}).get('tree', {}).get('nodes', [])}
    for tab in outline.get('catalog', {}).get('tabs', []):
        for row, _ in tab['rows']:
            shown |= {row, *found.above(row)}
    problems = []
    unplaced = [key for key in found.items if key not in shown]
    if unplaced and ('treemap' in outline or 'catalog' in outline):
        problems.append(Problem('unplaced_item', 'project.json', 'outline', f'{len(unplaced)} of {len(found.items)} items are '
                                f'shown by no format in use: {_named(unplaced)}'))
    items = {key: dict(label=item['label'], parent=item.get('parent') if item.get('parent') in shown else None, what=item['what'],
                       fields=item['fields'], own=item['own'],
                       sources=[{k: row.get(k, '') for k in ('id', 'supports', 'limit')} for row in item['sources']],
                       related=[other for other in item['related'] if other in shown],
                       basis=found.basis(key, project.sources, build.strings['shell']))
             for key, item in found.items.items() if key in shown}
    return items, problems


def document(build):
    """The data of one document and the problems in its outline."""
    project, frames = build.project, {f.id: f for f in build.frames}
    outline, problems = {}, []
    for name in project.meta.get('formats') or []:
        raw = (project.meta.get('outline') or {}).get(name)
        if name not in BUILDERS:
            problems.append(Problem('spec', 'project.json', f'formats {quote(name)}', 'this format is not built yet',
                                    'run "formats" and use one that is built'))
        elif not isinstance(raw, dict):
            problems.append(Problem('spec', 'project.json', f'outline.{name}', 'missing',
                                    f'add the outline of the {name} format; see its format reference'))
        else:
            made, found = BUILDERS[name](raw, build)
            if made is not None:        # an outline that names nothing to show has said why
                outline[name] = made
            problems += found
    placed = _appearance(outline)
    unplaced = [sid for sid in frames if sid not in placed]
    if unplaced:
        problems.append(Problem('unplaced_screen', 'project.json', 'outline', f'{len(unplaced)} of {len(frames)} screens are '
                                f'shown by no format in use: {_named(unplaced)}'))
    order = list(dict.fromkeys(placed + list(frames)))
    used = {e['ref'] for f in frames.values() for e in f.drawn}
    refs = {key: dict(label=ref['label'], kind=ref.get('kind'), purpose=ref['purpose'], own=ref['own'],
                      convention=ref.get('convention'),
                      sources=[{k: row.get(k, '') for k in ('id', 'supports', 'limit')} for row in ref['sources']])
            for key, ref in sorted(project.refs.items()) if key in used}
    items, found = _items(outline, build)
    problems += found
    drawn = [holder for diagram in outline.get('flow', {}).get('diagrams', []) for holder in (*diagram['nodes'], *diagram['edges'])]
    cited = {row['id'] for holder in (*refs.values(), *items.values(), *drawn) for row in holder['sources']}
    sources = {sid: dict(title=source.get('title'), type=source.get('type'))
               for sid, source in sorted(project.sources.items()) if sid in cited and isinstance(source, dict)}
    shown = [frames[sid] for sid in order]
    renders = [render for first in shown for f in (first, *first.pair) for render in (f, f.full) if render]

    def picture(f):
        """What the shell needs to show one frame: its size, its stored drawing, its elements."""
        return dict(canvas=f.canvas, w=f.width, h=f.height, top=f.top, frame=f.sha[:16], elements=f.elements,
                    **({'full': dict(frame=f.full.sha[:16], h=f.full.height, top=f.full.top, elements=f.full.elements, fold=f.full.fold)}
                       if f.full else {}))

    data = dict(
        project=dict({k: project.meta.get(k) for k in ('title', 'locale', 'date', 'data', 'formats', 'orientation')},
                     canvases=project.canvases if len(project.canvases) > 1 else None, touch=touches(build)),
        screens=[dict(id=f.id, title=f.title, mode=f.mode, purpose=f.purpose, state_of=f.state_of, base=f.base, draft=f.draft,
                      zones=f.zones, links=f.links, hidden=f.hidden, only=f.only, **picture(f),
                      **({'pair': [picture(other) for other in f.pair]} if f.pair else {})) for f in shown],
        refs=refs, items=items, sources=sources, outline=outline,
        frames={render.sha[:16]: render.svg for render in renders},     # one entry per distinct frame
        strings=build.strings['shell'])
    return data, problems
