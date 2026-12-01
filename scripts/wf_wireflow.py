"""Format "wireflow": a task as a map whose nodes are frames.

The outline declares each map as lanes of cells and a list of edges. This module checks
that against the frames that were built, turns frames and entries into the boxes of
wf_flow and declared links into its arrows, and returns what the page kit shows. An
arrow starts at the element that performs its link, so nothing on a map is drawn that
the screens do not already say.
"""
import hashlib

import wf_flow
import wf_spec
from wf_checks import SLUG, Problem, quote

SCALE = {True: 0.5, False: 0.25}        # a frame on a map: half size from a touch canvas, a quarter from a pointer one
SCALES = (0.2, 1)
LANE_CELLS = 8          # frames a lane holds before the map is better split
NAMED = 5               # screen ids the flow_unplaced warning spells out


def read(out, raw, build):
    """The maps of the outline as data for the shell, and the laid-out maps for a raster.
    `out` collects complaints about the outline (wf_formats)."""
    out.keys(raw, '', ('intro', 'maps'))
    listed = raw.get('maps')
    if not isinstance(listed, list) or not listed:
        out.bad('.maps', 'missing', 'list one map or more as {"id": …, "title": …, "lanes": […], "edges": […]}')
        listed = []
    read_maps, seen, away = [], set(), 0
    for m, spec in enumerate(listed):
        path = f'.maps[{m}]'
        if not isinstance(spec, dict):
            out.bad(path, 'not an object', 'write {"id": …, "title": …, "lanes": […], "edges": […]}')
            continue
        out.keys(spec, path, ('id', 'title', 'intro', 'lanes', 'edges', 'scale'))
        if not isinstance(spec.get('id'), str) or not SLUG.match(spec['id']) or spec['id'] in seen:
            out.bad(f'{path}.id', f'{spec.get("id")!r} is not a unique slug', 'use lower-case letters, digits and hyphens: the id is part of links')
            continue
        seen.add(spec['id'])
        passed = out.passed
        lanes = _lanes(out, spec, path, build.project)
        if lanes and out.passed > passed and not any(cell for _, cells in lanes for cell in cells):
            away += 1           # every screen of the map belongs to another canvas: the map is left out with them
        elif lanes:
            read_maps.append((path, spec, lanes))
    if away and not read_maps and away == len(listed):
        out.bad('.maps', f'every map shows only screens of another canvas than {build.project.canvases[0]}',
                'place screens this canvas draws on a map, or take "wireflow" out of "formats"')
        return None, {}
    home = {}           # screen id -> the first map that places it
    for _, spec, lanes in read_maps:
        for _, cells in lanes:
            for kind, key in (item for cell in cells for item in cell):
                if kind == 'frame':
                    home.setdefault(key, spec)
    maps, drawn = [], {}
    for path, spec, lanes in read_maps:
        data, laid = _map(out, path, spec, lanes, home, build)
        maps.append(data)
        drawn[spec['id']] = laid
    unplaced = [sid for sid in out.frames if sid not in home]
    if unplaced and read_maps:
        more = f' and {len(unplaced) - NAMED} more' if len(unplaced) > NAMED else ''
        out.problems.append(Problem('flow_unplaced', 'project.json', 'outline.wireflow', f'{len(unplaced)} of {len(out.frames)} screens '
                                    f'are on no map: {", ".join(unplaced[:NAMED])}{more}'))
    return dict(intro=out.text(raw, 'intro', ''), maps=maps), drawn


def _lanes(out, spec, path, project):
    """The lanes of a map as (title, cells); a cell is a list of ('frame', screen id) and
    ('entry', entry) items. None when the map cannot be laid out."""
    listed = spec.get('lanes')
    if not isinstance(listed, list) or not listed:
        out.bad(f'{path}.lanes', 'missing', 'list one lane or more as {"title": …, "cells": […]}')
        return None
    entries = {entry['key']: entry for entry in wf_spec.entries(project) or ()}
    declared = {entry['key'] for entry in wf_spec.entries(project, here=False) or ()}
    lanes, placed, holes = [], set(), set()         # holes: the columns where something is left out of this canvas
    for r, lane in enumerate(listed):
        at = f'{path}.lanes[{r}]'
        if not isinstance(lane, dict) or not isinstance(lane.get('cells'), list) or not lane['cells']:
            out.bad(at, 'needs "cells"', 'write {"title": …, "cells": [<screen id>, [<ids of one screen and its states>], {"entry": <key>}, null]}')
            return None
        out.keys(lane, at, ('title', 'cells'))
        cells = []
        for c, raw in enumerate(lane['cells']):
            cell, here, passed = [], f'{at}.cells[{c}]', out.passed
            if isinstance(raw, dict) and set(raw) == {'entry'}:
                if raw['entry'] not in declared:
                    out.bad(here, f'{raw["entry"]!r} is not an entry of the app',
                            f'use one of {", ".join(sorted(declared)) or "none: project.json declares no entry under app.entries"}')
                elif raw['entry'] in entries:
                    cell = [('entry', entries[raw['entry']])]
                else:
                    out.passed += 1     # it opens a screen of another canvas, and is left out with it
            elif isinstance(raw, list):
                ids = [sid for i, sid in enumerate(raw) if out.screen(sid, f'{here}[{i}]')]
                homes = {wf_spec.family(project, sid) for sid in ids}
                if len(raw) < 2 or len(homes) > 1:
                    out.bad(here, 'a stack holds two or more screens of one family' if len(raw) < 2 else
                            f'a stack mixes the families {", ".join(sorted(homes))}', 'stack a screen with its own states and views; '
                            'give every other screen a cell of its own')
                elif ids and ids[0] not in homes and homes <= set(ids):
                    out.bad(here, f'{quote(next(iter(homes)))} is not first in its stack', 'put the screen before its states')
                else:
                    cell = [('frame', sid) for sid in ids]
            elif raw is not None:
                cell = [('frame', raw)] if out.screen(raw, here) else []
            for kind, key in cell:
                name = key if kind == 'frame' else 'entry ' + key['key']
                if name in placed:
                    out.bad(here, f'{name!r} is placed twice on this map', 'keep one of the two cells')
                    cell = []
                placed.add(name)
            if not cell and out.passed > passed:
                holes.add(c)
            cells.append(cell)
        held = sum(1 for cell in cells if cell and cell[0][0] == 'frame')
        if held > LANE_CELLS:
            out.problems.append(Problem('flow_wide', 'project.json', f'outline.wireflow{at}',
                                        f'the lane holds {held} cells of frames, more than {LANE_CELLS}'))
        lanes.append((out.text(lane, 'title', at), cells))
    # a column that held only what this canvas leaves out takes no room: the map closes over the gap
    gone = [c for c in sorted(holes, reverse=True) if not any(cells[c] for _, cells in lanes if c < len(cells))]
    for _, cells in lanes:
        for c in gone:
            del cells[c:c + 1]
    return lanes


def _map(out, path, spec, lanes, home, build):
    """One map: its data for the shell and its layout."""
    project, frames, words = build.project, out.frames, build.strings
    placed = [key for _, cells in lanes for cell in cells for kind, key in cell if kind == 'frame']
    scale = spec.get('scale', SCALE[bool(placed) and frames[placed[0]].touch])
    if not isinstance(scale, (int, float)) or isinstance(scale, bool) or not SCALES[0] <= scale <= SCALES[1]:
        out.bad(f'{path}.scale', f'{scale!r}', f'use a number from {SCALES[0]} to {SCALES[1]}, or leave it out')
        scale = SCALE[True]
    cell_of = {key if kind == 'frame' else 'entry:' + key['key']: (r, c) for r, (_, cells) in enumerate(lanes)
               for c, cell in enumerate(cells) for kind, key in cell}
    links, rows = [], []                # resolved edges, then the same as rows of the edge list
    for _, cells in lanes:
        for kind, entry in (item for cell in cells for item in cell):
            if kind != 'entry':
                continue
            if entry['target'] not in placed:
                out.bad(f'{path}.lanes', f'the entry {quote(entry["key"])} opens {quote(entry["target"])}, which this map does not place',
                        'place that screen on this map, or move the entry to the map that holds it')
                continue
            links.append(dict(source='entry:' + entry['key'], target=entry['target'], entry=entry))
    listed = spec.get('edges', [])
    if not isinstance(listed, list):
        out.bad(f'{path}.edges', 'not a list', 'write [["<screen id>", "<link label>"], …]')
        listed = []
    for e, raw in enumerate(listed):
        found = _edge(out, f'{path}.edges[{e}]', raw, placed, home, spec, frames)
        if found and not any(found['source'] == other['source'] and found['link'] is other.get('link') for other in links):
            links.append(found)
        elif found:
            out.bad(f'{path}.edges[{e}]', 'listed twice', 'list each edge once')
    pairs = {(cell_of[link['source']], cell_of.get(link['target'])) for link in links}
    for link in links:      # a return says so in a word unless the frames show it: it ends on the screen under its
        if 'link' in link:  # source, or where an arrow of this map came from
            under = wf_spec.place(project, link['source'])[1]
            ends = link.get('to') or link['target']
            link['far'] = not (under and wf_spec.family(project, under) == wf_spec.family(project, ends)) \
                and (cell_of.get(link['target']), cell_of[link['source']]) not in pairs

    cards = {entry['key']: _card(out, path, entry, frames, project, words)
             for _, cells in lanes for cell in cells for kind, entry in cell if kind == 'entry'}
    heading = out.text(spec, 'title', path, required=True)

    def lay():
        """Nodes and arrows, made anew for each layout: a layout writes places into them."""
        grid = []
        for title, cells in lanes:
            grid.append((title, [[wf_flow.card('entry:' + key['key'], cards[key['key']])[0] if kind == 'entry' else
                                  wf_flow.Node(key, frames[key].width * scale, (frames[key].height - frames[key].top) * scale,
                                               title=frames[key].title, picture=frames[key])
                                  for kind, key in cell] for cell in cells]))
        arrows = []
        for link in links:
            if 'entry' in link:
                arrows.append(wf_flow.Edge(link['source'], link['target'], name=f'from the entry {quote(link["entry"]["key"])}'))
                continue
            went = link['link']
            turned = went['transition'] == 'back'
            word = words['flow']['transitions'].get(went['transition']) if not turned or link['far'] else None
            first = ' · '.join(filter(None, [words['shell']['gestures'].get(went['gesture']) if went['gesture'] != 'auto' else None,
                                             went['label'], word]))
            box = link.get('box')
            arrows.append(wf_flow.Edge(
                link['source'], link['target'], [first, went.get('condition')],
                anchor=[v * scale for v in box] if box else None,
                mark='clock' if went['gesture'] == 'auto' else 'tap' if went['gesture'] == 'tap' else 'touch',
                back=turned, stub=link.get('stub'), shut=link.get('shut', ()), name=f'{quote(went["label"])} from {quote(link["source"])}'))
        return wf_flow.Map(spec['id'], heading, grid, arrows, build.notice)

    laid = lay()
    overlay = laid.svg()
    if lay().svg() != overlay:
        out.problems.append(Problem('non_deterministic_render', 'project.json', f'outline.wireflow{path}', 'two layouts of the same outline differ'))
    for subject, detail, fix in laid.problems:
        out.problems.append(Problem('flow_route', 'project.json', f'outline.wireflow{path} › {subject}', detail, fix))
    by_name = {route.edge.name: route for route in laid.routes}
    for link in links:
        row = dict(to=link.get('to') or link['target'])
        if 'entry' in link:
            entry = link['entry']
            row.update(entry=entry['key'], kind=words['flow']['entries'][entry['kind']], text=_wording(project, entry)[0],
                       back=entry.get('back') if entry.get('back') in frames else None)
        else:
            went = link['link']
            row.update({'from': link['source'], 'link': went['label'], 'gesture': went['gesture'], 'transition': went['transition'],
                        'condition': went.get('condition', '')})
            route = by_name.get(f'{quote(went["label"])} from {quote(link["source"])}')
            if link.get('stub') and route is not None and route.stub:
                x0, y0, x1, y1 = route.stub
                row['stub'] = dict(map=link['map'], box=[round(v, 1) for v in (x0, y0, x1 - x0, y1 - y0)])
        rows.append(row)
    data = dict(id=spec['id'], title=laid.title, intro=out.text(spec, 'intro', path), w=round(laid.w, 1), h=round(laid.h, 1), scale=scale,
                nodes=[dict(screen=key, box=[round(v, 1) for v in (node.x, node.y, node.w, node.h)])
                       for key, node in laid.nodes.items() if node.picture is not None],
                edges=rows, overlay=overlay)
    laid.record = dict(width=data['w'], height=data['h'], scale=scale, nodes=len(laid.nodes), edges=len(laid.routes),
                       crossings=laid.crossings, tracks=laid.tracks, sha256=hashlib.sha256(overlay.encode('utf-8')).hexdigest())
    return data, laid


def _shut(box, touched):
    """The sides of its frame that a touched box cannot reach in a level line without crossing
    another box that can be touched. A box that holds it, or lies inside it, is not in the way."""
    x, y, w, h = box
    mid, sides = y + h / 2, set()
    for x0, y0, x1, y1 in touched:
        if not y0 < mid < y1 or x0 <= x + 0.5 and x1 >= x + w - 0.5 or x0 >= x - 0.5 and x1 <= x + w + 0.5:
            continue
        sides.add('right' if (x0 + x1) / 2 > x + w / 2 else 'left')
    return tuple(sorted(sides))


def _wording(project, entry):
    """An entry's text with its expressions read from the world, and the problems met."""
    return wf_spec.say(project, entry.get('text') or '', f'app.entries {quote(entry["key"])} text')


def _card(out, path, entry, frames, project, words):
    """The lines of an entry's box: its kind, its wording, and where back leads."""
    text, problems = _wording(project, entry)
    out.problems += problems
    parts = [(words['flow']['entries'][entry['kind']], 'caps')] + ([(text, 'text')] if text else [])
    if entry.get('back') in frames:
        parts.append((words['flow']['back'].replace('{screen}', frames[entry['back']].title), 'mute'))
    over = wf_flow.card('', parts)[1]
    if over:
        out.problems.append(Problem('flow_route', 'project.json', f'outline.wireflow{path} › entry {quote(entry["key"])}',
                                    f'its text needs {over} more lines than the box holds', 'shorten the text of the entry'))
    return parts


def _edge(out, path, raw, placed, home, spec, frames):
    """One listed edge resolved against its screen: the link, the element it starts at, and
    its end on this map or on another. None after a complaint."""
    if not isinstance(raw, list) or len(raw) not in (2, 3) or not all(isinstance(part, str) for part in raw):
        out.bad(path, 'not [screen, link label]', 'write ["<screen id>", "<link label>"]; add the ref of the element as a third '
                'item when several elements perform the link')
        return None
    sid, label, *ref = raw
    if sid not in placed:
        if sid not in out.unbuilt:
            out.bad(path, f'{sid!r} is not a screen on this map', 'place the screen in a cell, or take the edge from one that is placed')
        return None
    frame = frames[sid]
    link = next((link for link in frame.links if link['label'] == label), None)
    if link is None and label in frame.off:         # the link exists on another canvas: the edge is left out with it
        return None
    if link is None:
        out.bad(path, f'{quote(label)} is not a link that {quote(sid)} declares',
                f'use one of {", ".join(quote(link["label"]) for link in frame.links) or "none: the screen declares no link"}')
        return None
    found = dict(source=sid, target=link['target'], link=link)
    if link['gesture'] != 'auto':
        if label in frame.hidden:
            out.bad(path, f'link {quote(label)} is hidden on {quote(sid)} ({frame.hidden[label]})', 'take the edge from the state that draws it')
            return None
        doers = [e for e in frame.elements if label in e['links'] and (not ref or ref[0] in (e['key'], e['ref']))]
        if not doers:
            below = any(label in e['links'] for e in frame.drawn)
            out.bad(path, f'the element that performs {quote(label)} lies below the first screen of {quote(sid)}, and a map shows the first screen'
                    if below and not ref else f'no element{" " + quote(ref[0]) if ref else ""} in view on {quote(sid)} performs {quote(label)}',
                    'take the edge from a state scrolled to the element ("scroll": {"to": …}), or drop it' if below and not ref
                    else 'name the ref of an element that performs the link, or drop the third item')
            return None
        refs = sorted({e['ref'] for e in doers})
        if len(refs) > 1:
            out.bad(path, f'{len(refs)} elements perform {quote(label)}: {", ".join(refs)}', 'add the ref of the one the arrow starts at as a third item')
            return None
        x, y, w, h = min(doers, key=lambda e: e['n'])['box']
        found['box'] = (x, y - frame.top, w, h)
        found['shut'] = _shut(found['box'], frame.touched)
    if link['target'] not in placed:
        there = home.get(link['target'])
        if there is None or link['target'] not in frames:
            if link['target'] not in out.unbuilt:
                out.bad(path, f'{quote(label)} leads to {quote(link["target"])}, which no map places',
                        'place that screen on this map or on another one, or drop the edge')
            return None
        found.update(target=None, stub=[frames[link['target']].title, there.get('title', there['id'])], map=there['id'])
        found['to'] = link['target']
    return found
