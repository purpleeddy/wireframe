"""Format "sitemap": the pages, tabs, panels and states of a product as one outline.

The outline of the format is the tree itself: nodes inside nodes. A node that names a
screen takes its label, its kind and the line under it from that screen, and has to stand
where the screens put it: a state under its page, a sheet under the screen it opens over.
So the tree cannot say what the frames do not. A node without a screen says in words what
it is, and the page shows that no frame is drawn for it.
"""
import hashlib

import wf_spec
import wf_tree
from wf_checks import Problem, filled, quote

NAME = 'sitemap'
TOP = '0'               # the key of the node at the top; the nodes under it are numbered by their place: 1, 1.2, 1.2.1
KINDS = (*wf_spec.MODES, 'tab', 'group')    # what a node can be: the mode of a screen, a tab of the app, a heading over pages
PLACES = ('page', 'tab', 'group')           # where a user goes; these labels are bold, the rest belongs to a page
SHOWN = 2               # levels under the top that show before the reader unfolds anything
NAMED = 5               # screen ids the sitemap_unplaced warning spells out


def _home(project, sid):
    """The screen a screen belongs under, by what the screens say, and how: (screen id, words).
    None for a page that nothing is said about."""
    root, (_, base, _, parent) = wf_spec.family(project, sid), wf_spec.place(project, sid)
    if root != sid:
        return root, f'is a {project.screens[sid].get("mode")} of'
    if base:
        return base, 'opens over'
    return (parent, 'is pushed from') if parent else None


def read(out, raw, build):
    """The tree as data for the shell, and its layout for a raster: (data, outline), or
    (None, None) when the outline holds no node. `out` collects complaints about the outline."""
    out.keys(raw, '', ('title', 'intro', 'nodes'))
    project, words = build.project, build.strings['shell'][NAME]
    tabs = {tab['key']: tab for tab in (project.meta.get('app') or {}).get('tabs', [])}
    placed, about = {}, {}

    def node(spec, path, key, above):
        """One node as (what wf_tree needs, the nodes under it), or None after a complaint.
        `above` is the screen of the nearest node over it that names one."""
        if isinstance(spec, str):
            spec = {'screen': spec}
        if not isinstance(spec, dict):
            out.bad(path, 'not a node', 'write a screen id, {"screen": …}, {"tab": …} or {"label": …, "kind": …, "note": …}')
            return None
        out.keys(spec, path, ('screen', 'tab', 'label', 'kind', 'note', 'nodes'))
        sid, kind, label, note = (spec.get(name) for name in ('screen', 'kind', 'label', 'note'))
        if any(name in spec and not filled(spec[name]) for name in ('label', 'note')):
            out.bad(path, '"label" or "note" is not text', 'write it as one short line, or leave it out to take it from the screen')
            return None
        if 'tab' in spec:
            tab = tabs.get(spec['tab']) if isinstance(spec['tab'], str) else None
            if tab is None:
                out.bad(f'{path}.tab', f'{spec["tab"]!r} is not a tab of the app',
                        f'use one of {", ".join(tabs) or "none: project.json lists no tab under app.tabs"}')
                return None
            if sid is not None or kind is not None:
                out.bad(path, 'a tab brings its screen and its kind', 'leave "screen" and "kind" out')
            sid, kind, label = tab['root'], 'tab', label or tab['label']
        elif sid is not None and kind is not None:
            out.bad(f'{path}.kind', 'a node that names a screen is what the screen is', 'leave "kind" out')
        if sid is not None:
            if not out.screen(sid, path):
                return None
            if sid in placed:
                out.bad(path, f'{quote(sid)} stands in two nodes: also at {placed[sid]}', 'keep one of the two: a screen has one place in the tree')
                return None
            placed[sid] = path
            frame, home = out.frames[sid], _home(project, sid)
            if home and (above is None or wf_spec.family(project, above) != wf_spec.family(project, home[0])):
                out.bad(path, f'{quote(sid)} {home[1]} {quote(home[0])}, and stands under {quote(above) if above else "no screen"}',
                        f'move it under the node of {quote(home[0])}')
            kind = kind if 'tab' in spec else frame.mode
            label, note = label or frame.title, note or frame.purpose
        else:
            missing = [name for name, value in (('label', label), ('kind', kind), ('note', note)) if value is None]
            if missing or kind not in KINDS:
                out.bad(path, f'a node without a screen lacks {" and ".join(missing)}' if missing else f'kind {kind!r}',
                        'write "label", "kind" and "note"' if missing else f'use one of {", ".join(KINDS)}')
                return None
        listed = spec.get('nodes', [])
        if not isinstance(listed, list):
            out.bad(f'{path}.nodes', 'not a list', 'list the nodes that stand under this one')
            listed = []
        tail = words['kinds'][kind] + ('' if sid or kind == 'group' else f' · {words["no_frame"]}')
        about[key] = dict(label=label, kind=kind, screen=sid, note=note)
        under = [node(item, f'{path}.nodes[{i}]', f'{key}.{i + 1}', sid or above) for i, item in enumerate(listed)]
        return (key, label, tail, note, bool(sid), kind in PLACES), [made for made in under if made]

    listed = raw.get('nodes')
    if not isinstance(listed, list) or not listed:
        out.bad('.nodes', 'missing', 'list the top nodes of the product: a screen id, or {"screen": …, "nodes": […]}')
        return None, None
    top = [made for made in (node(item, f'.nodes[{i}]', str(i + 1), None) for i, item in enumerate(listed)) if made]
    if not top:
        return None, None
    heading = out.text(raw, 'title', '') or project.meta.get('title') or ''
    about[TOP] = dict(label=heading, kind=None, screen=None, note='')

    def grow(entry):
        """Nodes are made anew for each layout: a layout writes places and counts into them."""
        made = wf_tree.Node(*entry[0])
        made.children = [grow(child) for child in entry[1]]
        return made

    def lay():
        root = wf_tree.Node(TOP, heading, bold=True)
        root.children = [grow(entry) for entry in top]
        return wf_tree.Outline(NAME, heading, root, words['folded'], words['frame'], build.notice)

    laid = lay()
    drawing = laid.svg()
    if lay().svg() != drawing:
        out.problems.append(Problem('non_deterministic_render', 'project.json', f'outline.{NAME}', 'two layouts of the same nodes differ'))
    for kind, key, detail, fix in laid.problems:
        out.problems.append(Problem(kind, 'project.json', f'outline.{NAME} › node {quote(about[key]["label"])}', detail, fix))
    pages = [sid for sid, frame in out.frames.items() if frame.mode == 'page']
    loose = [sid for sid in pages if sid not in placed]
    if loose:
        more = f' and {len(loose) - NAMED} more' if len(loose) > NAMED else ''
        out.problems.append(Problem('sitemap_unplaced', 'project.json', f'outline.{NAME}', f'{len(loose)} of {len(pages)} pages stand in no node: '
                                    f'{", ".join(loose[:NAMED])}{more}'))
    laid.record = dict(width=laid.w, height=laid.h, levels=laid.levels, nodes=len(laid.nodes),
                       sha256=hashlib.sha256(drawing.encode('utf-8')).hexdigest())
    return dict(title=heading, intro=out.text(raw, 'intro', ''), shown=SHOWN, tree=laid.data(), nodes=about), laid
