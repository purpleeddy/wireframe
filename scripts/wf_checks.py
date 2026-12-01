"""Problems and the checks that run over built frames: references, actions, text lint.

Geometry problems are raised where they are measured (wf_canvas, wf_layout), spec
problems where they are read (wf_spec), and the problems of scenarios, rules and outlines
in their own modules; all of them are Problem objects from here, so every message has
the same shape: level, kind, screen, subject, numbers, fix direction.
"""
import re

ERROR, WARN = 'error', 'warn'

# kind -> (level, fix direction). references/spec.md lists the same kinds.
KINDS = {
    'spec': (ERROR, 'correct the spec'),
    'text_fit': (ERROR, 'shorten the text or widen its container'),
    'text_bounds': (ERROR, 'move the component inside its zone or shorten the text'),
    'para_lines': (ERROR, 'shorten the paragraph or raise "lines"'),
    'element_bounds': (ERROR, 'keep the component that carries the ref inside the frame'),
    'control_bounds': (ERROR, 'move the control inside its zone or narrow it'),
    'text_overlap': (ERROR, 'give the two texts separate rows or more width'),
    'control_overlap': (ERROR, 'separate the two controls with a gap or another row'),
    'text_crosses_control': (ERROR, 'move the text clear of the control'),
    'zone_overflow': (ERROR, 'remove or shorten content, or enlarge the zone rect'),
    'unknown_ref': (ERROR, 'add the key to refs.json or correct the ref'),
    'unused_ref': (WARN, 'reference it from a component or remove it from refs.json'),
    'unknown_source': (ERROR, 'add the source to sources.json or correct the id'),
    'source_row_incomplete': (ERROR, 'say what the source supports and what it does not show'),
    'unresolved_world_ref': (ERROR, 'add the path to world.json or correct the expression'),
    'bad_target': (ERROR, 'point the link at an existing screen id'),
    'sheet_without_base': (ERROR, 'set "base" to the screen the sheet opens over'),
    'duplicate_id': (ERROR, 'give every screen its own id'),
    'unknown_parent': (ERROR, 'name the id of the item it stands under, or leave "parent" out for the top'),
    'item_cycle': (ERROR, 'take one "parent" out of the ring'),
    'item_without_basis': (ERROR, 'cite a source with what it supports and its limit, or say under "own" what is the author\'s'),
    'unknown_related': (ERROR, 'name the id of another item, or take the entry out'),
    'no_match': (ERROR, 'name something the rows have, or take the entry out'),
    'tree_depth': (ERROR, 'take a level out, or draw the deepest branch as a tree of its own'),
    'undrawn_action': (ERROR, 'name the label in a component\'s "links", or list it under "hide" with the reason'),
    'non_deterministic_render': (ERROR, 'report it: one spec produced two different frames'),
    'scenario_edge': (ERROR, 'take a link the step\'s screen declares and draws, and that leads to the next step'),
    'keep_statement': (ERROR, 'put the statement back where the rule expects it, or correct the rule'),
    'forbid': (ERROR, 'remove the string; take it off the "forbid" list only if it may appear again'),
    'one_word': (ERROR, 'write the preferred word'),
    'touch_target': (ERROR, 'make it at least the minimum on both sides, or move its neighbour further away'),
    'keyboard_focus': (ERROR, 'set "focus": true on the one field being typed into, and keep it above the keyboard'),
    'gesture_alternative': (ERROR, 'name a link that reaches the same result with a tap under "alt" ("<screen>/<label>" when it '
                                   'is on another screen), or give the reason under "no_alt"'),
    'untargeted_choice': (ERROR, 'give it "ref" and "links" for where it leads, or mark it "dismiss": true when it only closes'),
    'no_way_back': (ERROR, 'declare and draw a link back'),
    'unreachable': (ERROR, 'declare and draw a link that leads to it from a screen an entry reaches, list it under "app.entries", '
                           'or mark it "draft": "<why it is not wired in yet>"'),
    'flow_route': (ERROR, 'give one of the two screens another cell, or move the edge to another map'),
    'flow_unplaced': (WARN, 'place each in a cell of a map, or leave it when the map is not meant to hold it'),
    'flow_wide': (WARN, 'split the task into two maps: a link from one to the other ends in a stub'),
    'sitemap_unplaced': (WARN, 'give each a node of the site map, or leave it when the map is not meant to hold it'),
    'primary_below_fold': (WARN, 'move it above the fold or into a fixed band at the bottom; leave it when what is above has to be read first'),
    'unplaced_screen': (WARN, 'place them in the outline of a format in use, or remove the screens'),
    'unplaced_item': (WARN, 'place them under the root of the tree or under a tab, or take them out of items.json'),
    'duplicate_text': (WARN, 'state it once'),
    'dot_chain': (WARN, 'split the chain into columns, a kv list or a band'),
    'long_text': (WARN, 'cut it to what the reader needs to act; move the rest to the zone "why"'),
    'rationale_in_frame': (WARN, 'move the reason to the zone "why" or the ref "purpose"'),
    'filler': (ERROR, 'delete the filler phrase'),
    'purpose_restates_label': (ERROR, 'say what the element is for, not what it is called'),
    'stiff_text': (WARN, 'say it as you would to the reviewer: a short sentence in everyday words, with the polite ending '
                         'of the document\'s language (text-rules.md, rule 19)'),
    'uneven_panels': (WARN, 'build every panel of the grid from the same parts in the same order: a dash where a value is '
                            'missing, the same control on each panel or on none'),
}

# Prose roles a frame's text is recorded under, with the length a reader takes in at a glance.
# Labels and data cells are recorded under other roles: they are not measured for length or repeats.
LIMITS = {'line': 96, 'para': 240}
CHAIN_PARTS = 4         # a text with this many dot-joined clauses is a chain
NEW_WORDS = 2           # words a purpose must add to its label
SLUG = re.compile(r'[a-z0-9][a-z0-9-]*$')       # an id that becomes part of a link


class Problem:
    def __init__(self, kind, screen, where, detail, fix=None, level=None):
        self.kind, self.screen, self.where, self.detail = kind, screen, where, detail
        self.level = level or KINDS[kind][0]        # a kind has one level; touch_target alone lowers it, for a text link
        self.fix = fix or KINDS[kind][1]

    def line(self):
        return f'{self.level} {self.kind} · {self.screen} · {self.where}: {self.detail} → {self.fix}'

    def record(self):
        return dict(level=self.level, kind=self.kind, screen=self.screen, message=self.line())


def filled(value):
    """A text with something in it: what a required field must hold."""
    return isinstance(value, str) and bool(value.strip())


def quote(text, limit=48):
    text = ' '.join(str(text).split())
    return '"' + (text if len(text) <= limit else text[:limit - 1] + '…') + '"'


def check_basis(bad, rows, sources, row_keys=None, require=False, own=()):
    """The source rows of one holder (a reference, an item, a box or an arrow), checked:
    each row cites a known source and says what it supports and its limit; with `row_keys`
    a row holds no other property; with `require` a holder without rows must say what is
    the author's own. `bad(detail, fix, kind)` records a problem."""
    for row in rows:
        if row.get('id') not in sources:
            bad(f'cites source {row.get("id")!r}, which sources.json does not have', None, 'unknown_source')
        missing = [name for name in ('supports', 'limit') if not filled(row.get(name))]
        if missing:
            bad(f'source row {row.get("id")!r} lacks {" and ".join(missing)}', None, 'source_row_incomplete')
        for name in sorted(set(row) - set(row_keys)) if row_keys is not None else ():
            bad(f'source row {row.get("id")!r} has an unknown property "{name}"', f'a row takes {list(row_keys)}', 'spec')
    if require and not rows and not own:
        bad('has no source row and is not marked as the author\'s own',
            'cite a source under "sources" with what it supports and its limit, or say under "own" what is the author\'s',
            'item_without_basis')


def references(project, frames, complete=True, elsewhere=None, spared=()):
    """Refs and link targets across the whole project. A reference counts as unused only
    when every screen was built: a screen that stopped on an error may be the one that draws it.
    `elsewhere` maps the screens that exist on another canvas only to that canvas, and
    `spared` holds the references those screens name."""
    out, used = [], set()
    for frame in frames:
        for element in frame.drawn:
            used.add(element['ref'])
            if element['ref'] not in project.refs:
                out.append(Problem('unknown_ref', frame.id, f'ref {quote(element["ref"])}',
                                   'no such key in refs.json'))
        for link in frame.links:
            if link['target'] not in project.screens:
                out.append(Problem('bad_target', frame.id, f'link {quote(link["label"])}',
                                   f'target {quote(link["target"])} is not a screen'))
            elif link['target'] in (elsewhere or ()):
                there = elsewhere[link['target']]
                out.append(Problem('bad_target', frame.id, f'link {quote(link["label"])}', f'target {quote(link["target"])} exists on {there} only',
                                   f'limit the link to that canvas with "on": "{there}", or draw the target on this canvas too'))
    for key in sorted(set(project.refs) - used - set(spared)) if complete else ():
        out.append(Problem('unused_ref', 'refs.json', f'ref {quote(key)}', 'no component carries it'))
    return out


def actions(frame):
    """Every declared link is drawn on an element or hidden with a reason."""
    out = []
    declared = {link['label'] for link in frame.links}
    drawn = {label for element in frame.drawn for label in element['links']}
    for label in sorted(drawn - declared):
        out.append(Problem('spec', frame.id, f'links {quote(label)}', 'a component performs a link the screen does not declare',
                           'declare it under "links" or correct the label'))
    for label in sorted(set(frame.hidden) - declared):
        out.append(Problem('spec', frame.id, f'hide {quote(label)}', 'hides a link the screen does not declare',
                           'correct the label or remove the entry'))
    for link in frame.links:
        if link.get('gesture') == 'auto':       # nothing is touched, so no element performs it
            continue
        if link['label'] not in drawn and link['label'] not in frame.hidden:
            out.append(Problem('undrawn_action', frame.id, f'link {quote(link["label"])}',
                               f'declared for target {quote(link["target"])} but no component performs it'))
    return out


def touch_targets(canvas):
    """Every box a finger acts on reaches the canvas's minimum on both sides.

    The boxes are the recorded hits and the elements that perform a link. A box that holds
    another one is a container and is not measured. Each remaining box may grow about its
    centre up to the minimum, but only as far as halfway to a neighbour that wants the same room.
    """
    least, boxes = canvas.p.touch, {}
    for x0, y0, x1, y1, name, soft in canvas.hits:
        boxes.setdefault(tuple(round(v, 1) for v in (x0, y0, x1, y1)), (quote(name), soft))
    for element in canvas.elements:
        x, y, w, h = element['box']
        if element['links']:
            boxes.setdefault(tuple(round(v, 1) for v in (x, y, x + w, y + h)), (f'ref {quote(element["ref"])}', False))

    def holds(a, b):
        return a != b and a[0] <= b[0] + 0.5 and a[1] <= b[1] + 0.5 and a[2] >= b[2] - 0.5 and a[3] >= b[3] - 0.5

    leaves = [box for box in boxes if not any(holds(box, other) for other in boxes)]

    def grown(box):
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        half_w, half_h = max(box[2] - box[0], least) / 2, max(box[3] - box[1], least) / 2
        return [cx - half_w, cy - half_h, cx + half_w, cy + half_h]

    out = []
    for box in leaves:
        if box[2] - box[0] >= least and box[3] - box[1] >= least:
            continue
        region, nearest = grown(box), None
        for other in leaves:
            wants = grown(other)
            if other == box or min(region[2], wants[2]) - max(region[0], wants[0]) <= 0.5 \
                    or min(region[3], wants[3]) - max(region[1], wants[1]) <= 0.5:
                continue
            gap_x, gap_y = max(other[0] - box[2], box[0] - other[2]), max(other[1] - box[3], box[1] - other[3])
            if max(gap_x, gap_y) < 0:
                continue        # the two overlap as drawn: control_overlap reports that
            axis = 0 if gap_x >= gap_y else 1
            if other[axis] >= box[axis + 2]:
                region[axis + 2] = min(region[axis + 2], (box[axis + 2] + other[axis]) / 2)
            else:
                region[axis] = max(region[axis], (other[axis + 2] + box[axis]) / 2)
            if nearest is None or max(gap_x, gap_y) < nearest[1]:
                nearest = (boxes[other][0], max(gap_x, gap_y))
        w, h = region[2] - region[0], region[3] - region[1]
        if w < least - 0.5 or h < least - 0.5:
            name, soft = boxes[box]
            out.append(Problem('touch_target', canvas.screen, name, f'hit region {w:.0f}×{h:.0f}px (drawn {box[2] - box[0]:.0f}×'
                               f'{box[3] - box[1]:.0f}px), minimum {least}×{least}px on {canvas.p.name}; {nearest[0]} is {nearest[1]:.0f}px away',
                               level=WARN if soft else None))
    return out


def keyboard_focus(drawing):
    """A keyboard is up for one field, and that field shows in full above it."""
    fields, shown = drawing.whole.focused, drawing.view.focused
    if len(fields) != 1:
        return [Problem('keyboard_focus', drawing.view.screen, 'keyboard', f'{len(fields)} fields have "focus": true, one expected')]
    if not shown or not shown[0][4]:
        x, y, w, h, _ = shown[0] if shown else fields[0]
        return [Problem('keyboard_focus', drawing.view.screen, 'keyboard', f'the focused field (y {y:.0f}–{y + h:.0f}) does not show in '
                        'full above the keyboard', 'move the field up, or shorten what stands above it')]
    return []


def below_fold(drawing):
    """A primary action in the scrolling band that the first screen does not show."""
    return [Problem('primary_below_fold', drawing.view.screen, f'button {quote(label)}', f'starts at y {box[1]:.0f}; the first '
                    f'screen ends at y {drawing.fold:.0f}')
            for box, zone, label in drawing.full.primary if zone == drawing.scrolls and box[1] >= drawing.fold - 0.5]


def ways(project, frames, place, family, entries=None):
    """Paths between screens: a gesture has a plain alternative, a screen that was pushed or
    opened over another has a way back, and every screen can be reached from an entry.
    `place` and `family` are wf_spec's; `entries` are the declared ways into the app, or None."""
    out = []
    for i, entry in enumerate(entries or ()):
        if entry['kind'] != 'launch' and not entry.get('back'):
            out.append(Problem('no_way_back', 'project.json', f'app.entries[{i}]', f'a {entry["kind"]} opens {quote(entry["target"])} '
                               'with no screen under it, and the entry names none', 'set "back" to the screen the system\'s back returns to'))
    for frame in frames.values():
        performed = {label for element in frame.drawn for label in element['links']}
        for link in frame.links:
            if link['gesture'] in ('tap', 'auto') or link.get('no_alt'):
                continue
            where, _, label = str(link.get('alt') or '').partition('/')
            holder, label = (frames.get(where), label) if label and where in project.screens else (frame, link.get('alt'))
            other = next((l for l in holder.links if l['label'] == label), None) if holder and label else None
            if other is None or other['gesture'] != 'tap' or other is link or label in holder.hidden:
                detail = f'{link["gesture"]} has no alternative' if not link.get('alt') else \
                    f'its alternative {quote(link["alt"])} is not a link performed with a tap on {quote(holder.id if holder else where)}'
                out.append(Problem('gesture_alternative', frame.id, f'link {quote(link["label"])}', detail))
        surface, base, _, parent = place(project, frame.id)

        def leads(to):
            return any(link['label'] in performed and family(project, link['target']) == family(project, to) for link in frame.links)

        if parent and not (frame.back or leads(parent)):
            out.append(Problem('no_way_back', frame.id, 'nav.parent', f'the screen is pushed from {quote(parent)} and nothing on it leads back',
                               f'draw a navbar (its back control follows from "nav.parent"), or declare and draw a link to {quote(parent)}'))
        if base and (frame.touch or entries) and not (frame.dismisses or leads(base)):
            out.append(Problem('no_way_back', frame.id, surface, f'nothing on this {surface} returns to {quote(base)}',
                               f'declare and draw a link to {quote(base)} (a close or a cancel control), or mark the button that closes it "dismiss": true'))
    return out + _reach(project, frames, family, entries)


def _reach(project, frames, family, entries):
    """Screens no entry reaches. A screen with its states and views is one place: a link
    that leads to any of them reaches all, and a link drawn on any of them leaves from it.
    A pointer project is asked only once it declares its entries."""
    if not entries:         # an empty list: the entries were declared and refused, which is already reported
        if entries is not None or not any(frame.touch for frame in frames.values()):
            return []
        return [Problem('unreachable', 'project.json', 'app.entries', 'no entry is declared, so nothing says how the first screen is reached',
                        'add "entries": [{"key": "launch", "kind": "launch", "target": "<first screen>"}] under "app"')]
    leads = {}
    for frame in frames.values():
        performed = {label for element in frame.drawn for label in element['links']}
        leads.setdefault(family(project, frame.id), set()).update(
            family(project, link['target']) for link in frame.links
            if link['target'] in project.screens and link['label'] not in frame.hidden
            and (link['label'] in performed or link.get('gesture') == 'auto'))
    reached, queue = set(), [family(project, entry['target']) for entry in entries]
    while queue:
        at = queue.pop()
        if at not in reached:
            reached.add(at)
            queue += sorted(leads.get(at, ()))
    return [Problem('unreachable', sid, 'screen', 'no entry reaches it through links that are drawn')
            for sid in frames if family(project, sid) == sid and sid not in reached and not project.screens[sid].get('draft')]


def norm(text):
    """Text as the phrase checks compare it: lower case, each run of whitespace one space."""
    return ' '.join(str(text).lower().split())


def matcher(phrases):
    """A function that returns the first of `phrases` a text contains, or None. A Latin
    phrase matches as whole words; other scripts have no word boundary to test, so a
    phrase in them matches anywhere."""
    tests = [(phrase, norm(phrase)) for phrase in phrases]
    tests = [(phrase, low, re.compile(r'(?<!\w)' + re.escape(low) + r'(?!\w)') if low.isascii() else None)
             for phrase, low in tests if low]

    def find(text):
        text = norm(text)
        for phrase, low, pattern in tests:
            if pattern.search(text) if pattern else low in text:
                return phrase
        return None
    return find


def stiff(words):
    """A function that says why a note reads as translated or machine-made, or None: a phrase of
    the locale's `stiff` list, or a sentence that ends in a plain ending and not a polite one.
    A locale with empty lists (English) checks nothing."""
    phrase = matcher(words.get('stiff', []))
    plain, polite = tuple(words.get('plain_end', [])), tuple(words.get('polite_end', []))

    def find(text):
        hit = phrase(text)
        if hit:
            return f'reads as translated or machine-made ({quote(hit)})'
        for sentence in re.split(r'[.!?\n]+', str(text)):
            sentence = sentence.strip(' "\'”’)')
            if plain and sentence.endswith(plain) and not sentence.endswith(polite):
                return f'a sentence ends in the plain form ({quote(sentence[-8:])}), not the polite one'
        return None
    return find


def uneven_panels(sid, content):
    """Panels of one grid built from different parts: a set of cards is read as one kind of
    thing, and a card with another sequence of parts reads as a different thing or a gap."""
    out = []

    def parts(panel):
        return [next(iter(k)) for k in panel['panel'] if isinstance(k, dict) and k and next(iter(k)) != 'spacer']

    def walk(node):
        if isinstance(node, list):
            for kid in node:
                walk(kid)
            return
        if not isinstance(node, dict) or not node:
            return
        kind = next(iter(node))
        kids = node[kind] if kind in ('row', 'col', 'grid', 'panel', 'choices', 'popover') else None
        if not isinstance(kids, list):
            return
        if kind == 'grid':
            panels = [kid for kid in kids if isinstance(kid, dict) and kid and next(iter(kid)) == 'panel' and isinstance(kid['panel'], list)]
            shapes = [parts(panel) for panel in panels]
            if len(panels) >= 2 and len(panels) == len(kids) and any(shape != shapes[0] for shape in shapes):
                odd = next(i for i, shape in enumerate(shapes) if shape != shapes[0])
                out.append(Problem('uneven_panels', sid, f'grid of {len(panels)} panels',
                                   f'panel {odd + 1} is {" + ".join(shapes[odd]) or "empty"}, panel 1 is {" + ".join(shapes[0]) or "empty"}'))
        walk(kids)
    walk(list(content.values()) if isinstance(content, dict) else content)
    return out


def lint_frame(frame, words):
    """Text rules for what a frame says. `words` is the locale's lint table."""
    out, seen = [], {}
    filler, rationale = matcher(words['filler']), matcher(words['rationale'])
    for role, text in frame.copy:
        if len(text.split(' · ')) >= CHAIN_PARTS:
            out.append(Problem('dot_chain', frame.id, f'text {quote(text)}',
                               f'{len(text.split(" · "))} clauses joined by dots, limit {CHAIN_PARTS - 1}'))
        hit = rationale(text)
        if hit:
            out.append(Problem('rationale_in_frame', frame.id, f'text {quote(text)}', f'explains a reason ({quote(hit)})'))
        hit = filler(text)
        if hit:
            out.append(Problem('filler', frame.id, f'text {quote(text)}', f'contains {quote(hit)}'))
        if role not in LIMITS:
            continue
        key = norm(text)
        if len(key.split()) >= 3:
            seen[key] = seen.get(key, 0) + 1
            if seen[key] == 2:
                out.append(Problem('duplicate_text', frame.id, f'text {quote(text)}', 'drawn more than once'))
        if len(text) > LIMITS[role]:
            out.append(Problem('long_text', frame.id, f'text {quote(text)}',
                               f'{len(text)} characters, limit {LIMITS[role]}'))
    return out


def _content_words(text):
    return {w for w in re.findall(r'\w+', text.lower()) if len(w) > 2}


def lint_refs(project, words):
    """Text rules for the notes a reader opens: purposes and zone reasons."""
    out = []
    filler, stiffness = matcher(words['filler']), stiff(words)
    for key, ref in sorted(project.refs.items()):
        added = _content_words(ref['purpose']) - _content_words(ref['label'])
        if len(added) < NEW_WORDS:
            out.append(Problem('purpose_restates_label', 'refs.json', f'ref {quote(key)}',
                               f'purpose {quote(ref["purpose"])} adds {len(added)} word(s) to label '
                               f'{quote(ref["label"])}, at least {NEW_WORDS} expected'))
        hit = filler(ref['purpose'])
        if hit:
            out.append(Problem('filler', 'refs.json', f'ref {quote(key)} purpose', f'contains {quote(hit)}'))
        for where, text in [('purpose', ref['purpose'])] + [(f'own {quote(item)}', item) for item in ref.get('own', [])]:
            why = stiffness(str(text))
            if why:
                out.append(Problem('stiff_text', 'refs.json', f'ref {quote(key)} {where}', why))
    for sid, screen in project.screens.items():
        why = stiffness(str(screen.get('purpose', '')))
        if why:
            out.append(Problem('stiff_text', sid, 'screen purpose', why))
        for zone in screen.get('zones', []):
            hit = filler(str(zone.get('why', '')))
            if hit:
                out.append(Problem('filler', sid, f'zone {quote(zone.get("key", ""))} why', f'contains {quote(hit)}'))
            why = stiffness(str(zone.get('why', '')))
            if why:
                out.append(Problem('stiff_text', sid, f'zone {quote(zone.get("key", ""))} why', why))
    return out
