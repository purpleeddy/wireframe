"""Format "flow": a process or a structure as a diagram of boxes and arrows.

`src/flows.json` maps an id to a diagram: lanes of cells that name its boxes, the boxes
with their words, the arrows between them and the groups some boxes form. This module
checks a diagram, turns it into the boxes and arrows of wf_flow, and returns what the
page kit shows. Nothing is placed by hand: the cells say where a box stands, and the
router finds every line. In a document of facts each box and each arrow says what it
rests on, as an item does.
"""
import hashlib

import wf_flow
import wf_fonts as fonts
import wf_items
from wf_canvas import caps
from wf_checks import SLUG, Problem, check_basis, filled, matcher, quote, stiff
from wf_tokens import DEFAULT_PROFILE, PAPER, PROFILES, SEL

NAME, FILE = 'flow', 'flows.json'
KINDS = ('step', 'decision', 'store', 'external', 'start', 'end')
STATUS = ('planned', 'optional')        # what is not there yet, or not always: drawn dashed, with its word
NUMBERED = ('step', 'decision')         # the kinds that are steps of a process and take a number
BOX_W, BOX_H = wf_flow.CARD_W, 64       # every box: a row for its number and its word, and two lines of label
LINES = 2
PITCH = 22              # between the arrows that leave one side of a box: a one-line label fits between two of them
COLUMNS = 12            # columns a diagram holds before it is better split
DIAGRAM_KEYS = ('title', 'intro', 'numbered', 'lanes', 'nodes', 'edges', 'groups')
NODE_KEYS = ('kind', 'label', 'what', 'status', 'sources', 'own')
EDGE_KEYS = ('from', 'to', 'label', 'condition', 'status', 'sources', 'own')
EDGE_FORM = 'write ["<from>", "<to>"], add a label and a condition as third and fourth item, or write {"from": …, "to": …, "label": …}'
REROUTE = 'move one of the two boxes to another cell, or take an arrow out: a side of a box holds three'


class _Check:
    """One diagram being read: collects complaints with the diagram and the part they concern."""

    def __init__(self, key, sources, factual):
        self.key, self.sources, self.factual, self.problems = key, sources, factual, []

    def bad(self, where, detail, fix, kind='spec'):
        self.problems.append(Problem(kind, FILE, f'flow {quote(self.key)}{" › " + where if where else ""}', detail, fix))

    def keys(self, obj, where, allowed):
        for name in sorted(set(obj) - set(allowed)):
            self.bad(where, f'unknown property "{name}"', f'use one of {list(allowed)}')

    def basis(self, where, holder):
        """The source rows and own entries of a box or an arrow, checked; both lists are left well-formed."""
        own, rows = holder.get('own', []), holder.get('sources', [])
        if not isinstance(own, list) or not all(filled(entry) for entry in own):
            self.bad(where, '"own" is not a list of texts', 'list what in it is the author\'s own')
            own = []
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            self.bad(where, '"sources" is not a list of rows', 'write [{"id": …, "supports": …, "limit": …}]')
            rows = []
        check_basis(lambda detail, fix, kind: self.bad(where, detail, fix, kind), rows, self.sources, wf_items.ROW_KEYS, self.factual, own)
        return own, [{name: row.get(name, '') for name in wf_items.ROW_KEYS} for row in rows]


def _nodes(out, raw):
    """The boxes of a diagram by id, each with its words checked and its label set in lines."""
    if not isinstance(raw, dict) or not raw:
        out.bad('nodes', 'missing', 'write {"<id>": {"label": …}, …}')
        return {}
    nodes, room = {}, BOX_W - 2 * wf_flow.CARD_PAD
    for key, node in raw.items():
        where = f'node {quote(key)}'
        if not isinstance(node, dict) or not filled(node.get('label')):
            out.bad(where, 'needs "label"', f'write {{"label": …}}, with {list(NODE_KEYS)} as needed')
            continue
        if not SLUG.match(key):
            out.bad(where, 'the id is part of links', 'use lower-case letters, digits and hyphens')
        out.keys(node, where, NODE_KEYS)
        kind, status = node.get('kind', 'step'), node.get('status')
        if kind not in KINDS or status is not None and status not in STATUS:
            out.bad(where, f'kind {kind!r}' if kind not in KINDS else f'status {status!r}',
                    f'use one of {", ".join(KINDS)}' if kind not in KINDS else f'use one of {", ".join(STATUS)}, or leave it out')
            kind, status = kind if kind in KINDS else 'step', None
        what = node.get('what', '')
        if not isinstance(what, str) or 'what' in node and not filled(what):
            out.bad(where, '"what" is not text', 'say in a sentence what happens here, or leave it out')
            what = ''
        lines = fonts.wrap(node['label'], room, wf_flow.TEXT)
        if len(lines) > LINES:
            out.bad(where, f'label {quote(node["label"])} needs {len(lines)} lines of {room}px, a box holds {LINES}',
                    'shorten the label: the full wording belongs in "what"', 'text_fit')
        own, rows = out.basis(where, node)
        nodes[key] = dict(kind=kind, status=status, label=node['label'], lines=lines[:LINES], what=what, own=own, sources=rows)
    return nodes


def _lanes(out, raw, nodes):
    """The lanes as (title, cells) and the cell of every box that stands in one: (lanes, cell of)."""
    if not isinstance(raw, list) or not raw:
        out.bad('lanes', 'missing', 'list one lane or more as {"title": …, "cells": ["<node id>", null, …]}')
        return [], {}
    lanes, cell_of = [], {}
    for r, lane in enumerate(raw):
        where = f'lanes[{r}]'
        if not isinstance(lane, dict) or not isinstance(lane.get('cells'), list) or not lane['cells']:
            out.bad(where, 'needs "cells"', 'write {"title": …, "cells": ["<node id>", null, …]}')
            continue
        out.keys(lane, where, ('title', 'cells'))
        title = lane.get('title', '')
        if not isinstance(title, str):
            out.bad(where, '"title" is not text', 'name who acts in this lane, or leave it out')
            title = ''
        cells = []
        for c, key in enumerate(lane['cells']):
            if key is not None and (not isinstance(key, str) or key not in nodes):
                out.bad(f'{where}.cells[{c}]', f'{key!r} is not a node of this diagram', f'use null or one of {", ".join(nodes) or "none"}')
                key = None
            elif key in cell_of:
                out.bad(f'{where}.cells[{c}]', f'{quote(key)} stands in two cells', 'keep one of the two')
                key = None
            if key is not None:
                cell_of[key] = (len(lanes), c)
            cells.append(key)
        lanes.append((title, cells))
    for key in nodes:
        if key not in cell_of:
            out.bad(f'node {quote(key)}', 'stands in no cell', 'name it in the cells of a lane')
    widest = max([len(cells) for _, cells in lanes] + [0])
    if widest > COLUMNS:
        out.bad('lanes', f'{widest} columns, more than {COLUMNS}', 'split the diagram in two, and end the first where the second begins', 'flow_wide')
    return lanes, cell_of


def _edges(out, raw, nodes, cell_of):
    """The arrows of a diagram, each as one shape whatever form it was written in."""
    if not isinstance(raw, list) or not raw:
        out.bad('edges', 'missing', f'list the arrows: {EDGE_FORM}')
        return []
    edges, seen = [], set()
    for e, spec in enumerate(raw):
        where, before = f'edges[{e}]', len(out.problems)
        if isinstance(spec, list) and 2 <= len(spec) <= 4 and all(isinstance(part, str) for part in spec):
            spec = dict(zip(('from', 'to', 'label', 'condition'), spec))
        if not isinstance(spec, dict) or not all(isinstance(spec.get(end), str) for end in ('from', 'to')):
            out.bad(where, 'not an arrow', EDGE_FORM)
            continue
        out.keys(spec, where, EDGE_KEYS)
        source, target, status, label, condition = (spec.get(name, '') for name in ('from', 'to', 'status', 'label', 'condition'))
        where = f'edge {quote(source)} → {quote(target)}'
        missing = [end for end in (source, target) if end not in cell_of]
        if missing:
            out.bad(where, f'{missing[0]!r} is not a node in a cell', f'use one of {", ".join(cell_of) or "none"}')
        elif source == target or (source, target, label) in seen:
            out.bad(where, 'leads to the box it leaves' if source == target else 'written twice', 'name another box' if source == target else 'keep one')
        elif status not in ('', *STATUS) or not isinstance(label, str) or not isinstance(condition, str):
            out.bad(where, f'status {status!r}' if status not in ('', *STATUS) else '"label" or "condition" is not text',
                    f'use one of {", ".join(STATUS)}, or leave it out' if status not in ('', *STATUS) else 'write each as one short line')
        if len(out.problems) > before:
            continue
        seen.add((source, target, label))
        own, rows = out.basis(where, spec)
        edges.append(dict(source=source, target=target, label=label, condition=condition, status=status or None, own=own, sources=rows,
                          back=cell_of[target][1] < cell_of[source][1]))
    return edges


def _paths(out, nodes, edges):
    """What the arrows have to add up to: no box alone, nothing into a start or out of an end, and a decision with labelled ways out."""
    for key, node in nodes.items():
        leaving, entering = [edge for edge in edges if edge['source'] == key], [edge for edge in edges if edge['target'] == key]
        where = f'node {quote(key)}'
        if not leaving and not entering:
            out.bad(where, 'no arrow leaves or reaches it', 'draw an arrow to or from it, or take the box out')
        if node['kind'] == 'start' and entering or node['kind'] == 'end' and leaving:
            out.bad(where, f'an arrow {"leads into this start" if node["kind"] == "start" else "leaves this end"}',
                    'turn the arrow round, or make the box a step')
        if node['kind'] == 'decision' and (len(leaving) < 2 or not all(edge['label'] for edge in leaving)):
            out.bad(where, f'a decision with {len(leaving)} ways out, {sum(1 for edge in leaving if edge["label"])} of them labelled',
                    'draw two arrows or more out of it and label each with its answer')


def _groups(out, raw, nodes, cell_of):
    """The groups as (title, node ids): each a rectangle of cells that holds none but its own boxes."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        out.bad('groups', 'not a list', 'write [{"title": …, "nodes": ["<node id>", …]}]')
        return []
    groups, boxes = [], []
    for g, group in enumerate(raw):
        where = f'groups[{g}]'
        members = group.get('nodes') if isinstance(group, dict) else None
        if not isinstance(members, list) or not members or not filled(group.get('title')) or any(key not in cell_of for key in members):
            out.bad(where, 'needs a "title" and "nodes" that stand in cells', 'write {"title": …, "nodes": ["<node id>", …]}')
            continue
        out.keys(group, where, ('title', 'nodes'))
        text, size = caps(group['title'], PROFILES[DEFAULT_PROFILE])
        if fonts.width(text, size, True) > BOX_W:
            out.bad(where, f'title {quote(group["title"])} is {fonts.width(text, size, True):.0f}px wide, the corner of a group holds {BOX_W}px',
                    'shorten the title', 'text_fit')
        rows, columns = ([cell_of[key][i] for key in members] for i in (0, 1))
        box = (min(rows), min(columns), max(rows), max(columns))
        inside = [key for key, (r, c) in cell_of.items() if box[0] <= r <= box[2] and box[1] <= c <= box[3] and key not in members]
        crossed = [other for other, held in boxes if box[0] <= held[2] and held[0] <= box[2] and box[1] <= held[3] and held[1] <= box[3]]
        if inside or crossed:
            out.bad(where, f'its outline would also hold {", ".join(quote(key) for key in inside)}' if inside else
                    f'its outline would cross that of the group {quote(crossed[0])}', 'group boxes that stand in one block of cells, with none but its own inside')
            continue
        boxes.append((group['title'], box))
        groups.append((group['title'], list(members)))
    return groups


def check(project):
    """Every diagram of flows.json, checked: (the diagrams that can be drawn, by id; the problems)."""
    raw, found, problems = project.flows, {}, []
    factual = project.meta.get('data') == 'factual'
    for key, spec in raw.items():
        out = _Check(key, project.sources, factual)
        if not isinstance(spec, dict) or not SLUG.match(key):
            out.bad('', 'not a diagram, or its id is not a slug', 'write "<id>": {"title": …, "lanes": […], "nodes": {…}, "edges": […]}; the id is part of links')
            problems += out.problems
            continue
        out.keys(spec, '', DIAGRAM_KEYS)
        if not filled(spec.get('title')) or not isinstance(spec.get('intro', ''), str) or not isinstance(spec.get('numbered', True), bool):
            out.bad('', '"title" is missing, "intro" is not text, or "numbered" is not true or false', 'name the diagram; "intro" and "numbered" may be left out')
        nodes = _nodes(out, spec.get('nodes'))
        lanes, cell_of = _lanes(out, spec.get('lanes'), nodes)
        edges = _edges(out, spec.get('edges'), nodes, cell_of)
        _paths(out, {name: node for name, node in nodes.items() if name in cell_of}, edges)
        groups = _groups(out, spec.get('groups'), nodes, cell_of)
        problems += out.problems
        if not any(problem.level == 'error' for problem in out.problems):
            found[key] = dict(title=spec['title'], intro=spec.get('intro', ''), numbered=spec.get('numbered', True), lanes=lanes, nodes=nodes,
                              edges=edges, groups=groups, cell_of=cell_of)
    return found, problems


def lint(diagrams, words):
    """Text rules for what a box says about itself. `words` is the locale's lint table."""
    out, filler, stiffness = [], matcher(words['filler']), stiff(words)
    for key, diagram in diagrams.items():
        for name, node in diagram['nodes'].items():
            wf_items.lint_holder(out, FILE, f'flow {quote(key)} › node {quote(name)}', node, filler, stiffness,
                                 'say what happens here, not what the box is called')
    return out


def texts(diagrams):
    """Every text of every diagram, as (file, subject, text): what the rules file reads."""
    for key, diagram in diagrams.items():
        where = f'flow {quote(key)}'
        yield FILE, f'{where} title', diagram['title']
        yield FILE, f'{where} intro', diagram['intro']
        for title, _ in diagram['lanes']:
            yield FILE, f'{where} lane', title
        for title, _ in diagram['groups']:
            yield FILE, f'{where} group', title
        holders = [(f'node {quote(name)}', node, ('label', 'what')) for name, node in diagram['nodes'].items()]
        holders += [(f'edge {quote(edge["source"])} → {quote(edge["target"])}', edge, ('label', 'condition')) for edge in diagram['edges']]
        for subject, holder, names in holders:
            for name in names:
                yield FILE, f'{where} › {subject} {name}', holder[name]
            for entry in holder['own']:
                yield FILE, f'{where} › {subject} own', entry
            yield from wf_items.source_texts(FILE, f'{where} › {subject}', holder['sources'])


def read(out, raw, build):
    """The diagrams of the outline as data for the shell, and their layouts for a raster.
    `out` collects complaints about the outline (wf_formats)."""
    out.keys(raw, '', ('intro', 'diagrams'))
    if not build.project.flows:         # the file is missing, empty or unreadable, and that has been said
        return None, {}
    listed = raw.get('diagrams', list(build.project.flows))
    if not isinstance(listed, list) or not listed:
        out.bad('.diagrams', 'missing' if not listed else 'not a list', 'list the ids of the diagrams of flows.json to show, or write the diagrams there')
        listed = []
    shown, drawn = [], {}
    for i, key in enumerate(listed):
        if not isinstance(key, str) or key not in build.project.flows or key in listed[:i]:
            out.bad(f'.diagrams[{i}]', f'{key!r} is {"listed twice" if key in listed[:i] else "not a diagram of flows.json"}',
                    f'use one of {", ".join(build.project.flows) or "none: flows.json holds no diagram"}, each once')
        elif key in build.diagrams:       # one that failed its check has said why
            data, drawn[key], problems = _lay(key, build.diagrams[key], build)
            out.problems += problems
            shown.append(data)
    return dict(intro=out.text(raw, 'intro', ''), diagrams=shown), drawn


def _lay(key, diagram, build):
    """One diagram laid out: its data for the shell, its layout, and what could not be routed."""
    words, nodes, edges = build.strings['shell'][NAME], diagram['nodes'], diagram['edges']
    numbers = dict(zip([name for name, node in nodes.items() if diagram['numbered'] and node['kind'] in NUMBERED], range(1, len(nodes) + 1)))
    notice = build.strings['caption'][NAME] if build.notice else ''

    def word(holder):
        """What the top row of a box, or the label of an arrow, says about its kind and whether it is there."""
        return ' · '.join(filter(None, [words['kinds'].get(holder.get('kind')), words['status'].get(holder['status'])]))

    def named(edge):
        return f'{quote(edge["label"])} from {quote(edge["source"])}' if edge['label'] else f'from {quote(edge["source"])} to {quote(edge["target"])}'

    def lay():
        """Boxes and arrows, made anew for each layout: a layout writes places into them."""
        boxes = {}
        for name, node in nodes.items():
            box = boxes[name] = wf_flow.Node(name, BOX_W, BOX_H, lines=[(line, 'text') for line in node['lines']])
            box.head, box.badge = word(node), str(numbers.get(name, ''))
            box.mark = node['kind'] if node['kind'] == 'decision' else None
            box.fill = SEL if node['kind'] in ('start', 'end') else PAPER
            box.dash, box.inner = node['kind'] == 'external' or bool(node['status']), node['kind'] == 'store'
            box.pitch, box.fan = PITCH, True
        grid = [(title, [list(filter(None, [boxes.get(name)])) for name in cells]) for title, cells in diagram['lanes']]
        arrows = [wf_flow.Edge(edge['source'], edge['target'], [' · '.join(filter(None, [edge['label'], word(edge).lower()])), edge['condition']],
                               back=edge['back'], dashed=bool(edge['status']), name=named(edge)) for edge in edges]
        return wf_flow.Map(key, diagram['title'], grid, arrows, notice, diagram['groups'])

    laid = lay()
    overlay = laid.svg()
    problems = []
    if lay().svg() != overlay:
        problems.append(Problem('non_deterministic_render', FILE, f'flow {quote(key)}', 'two layouts of the same diagram differ'))
    problems += [Problem('flow_route', FILE, f'flow {quote(key)} › {subject}', detail, fix or REROUTE) for subject, detail, fix in laid.problems]
    sources, shell = build.project.sources, build.strings['shell']

    def basis(holder):
        return dict(own=holder['own'], sources=holder['sources'], basis=wf_items.basis_line(holder, sources, shell))

    data = dict(
        id=key, title=diagram['title'], intro=diagram['intro'], numbered=diagram['numbered'], w=round(laid.w, 1), h=round(laid.h, 1),
        nodes=[dict(id=name, n=numbers.get(name), kind=node['kind'], status=node['status'], lane=diagram['lanes'][diagram['cell_of'][name][0]][0],
                    label=node['label'], what=node['what'], **basis(node),
                    box=[round(v, 1) for v in (laid.nodes[name].x, laid.nodes[name].y, BOX_W, BOX_H)]) for name, node in nodes.items()],
        edges=[dict({'from': edge['source'], 'to': edge['target']}, label=edge['label'], condition=edge['condition'], status=edge['status'],
                    back=edge['back'], **basis(edge)) for edge in edges],
        groups=[dict(title=title, nodes=members) for title, members in diagram['groups']], overlay=overlay)
    laid.record = dict(width=data['w'], height=data['h'], nodes=len(nodes), edges=len(laid.routes), crossings=laid.crossings, tracks=laid.tracks,
                       sha256=hashlib.sha256(overlay.encode('utf-8')).hexdigest())
    return data, laid, problems
