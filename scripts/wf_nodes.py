"""Check a resolved component tree against the vocabulary.

Runs after expressions are evaluated, so it sees the values the layout will see. Every
complaint names the path to the node and what is accepted in its place.
"""
from wf_checks import quote
from wf_components import LEAVES, REQUIRED, TONES, TOUCH_ONLY
from wf_layout import STACKS, kind_of
from wf_tokens import ROLES

COMMON = {'name': 'text', 'ref': 'text', 'links': 'texts', 'w': 'width', 'at': 'offset'}
RICH_CELL = {'t': 'text', 'b': 'text', 'bold': 'bool', 'mono': 'bool', 'tone': 'tone', 'trunc': 'bool'}
TAB_ITEM = {'t': 'text', 'ref': 'text', 'links': 'texts', 'disabled': 'bool'}
COLUMN = {'head': 'text', 'w': 'column', 'align': ('start', 'end')}


def _text(v):
    return isinstance(v, (str, int, float)) and not isinstance(v, bool)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0


def _width(v):
    return _num(v) or v in ('fill', 'hug') or (isinstance(v, str) and v.endswith('%') and v[:-1].replace('.', '', 1).isdigit())


KINDS = {
    'text': (_text, 'expected text'),
    'bool': (lambda v: isinstance(v, bool), 'expected true or false'),
    'num': (_num, 'expected a number'),
    'tone': (lambda v: v in TONES, f'expected one of {sorted(TONES)}'),
    'texts': (lambda v: isinstance(v, list) and all(_text(i) for i in v), 'expected a list of texts'),
    'ints': (lambda v: isinstance(v, list) and all(isinstance(i, int) for i in v), 'expected a list of whole numbers'),
    'list': (lambda v: isinstance(v, list), 'expected a list'),
    'nodes': (lambda v: isinstance(v, list), 'expected a list of components'),
    'map': (lambda v: isinstance(v, dict), 'expected an object'),
    'space': (lambda v: _num(v) or v == 'fill', 'expected a number or "fill"'),
    'width': (_width, 'expected a number, a percentage such as "40%", "fill" or "hug"'),
    'column': (lambda v: _num(v) or v == 'fill', 'expected a number or "fill"; leave it out to hug the content'),
    'offset': (lambda v: isinstance(v, list) and len(v) == 2 and all(_num(i) for i in v), 'expected [x, y]'),
}


def complaint(kind, value, scale=()):
    """Why `value` is not of `kind`, or None when it is. `scale` is the canvas's type scale."""
    if callable(kind):
        return kind(value, scale)
    if isinstance(kind, tuple):
        return None if value in kind else f'expected one of {list(kind)}'
    if kind == 'size':
        return None if value in scale or value in ROLES else f'expected a size on the scale {list(scale)}, or a role: {", ".join(ROLES)}'
    test, expected = KINDS[kind]
    return None if test(value) else expected


class _Check:
    def __init__(self, report, profile, surface='page'):
        self.report, self.profile, self.scale, self.surface = report, profile, profile.scale, surface
        self.names, self.wanted = set(), []

    def props(self, obj, allowed, where):
        for key, value in obj.items():
            if key not in allowed:
                self.report(where, f'unknown property "{key}"', f'use one of: {", ".join(sorted(allowed))}')
                continue
            why = complaint(allowed[key], value, self.scale)
            if why:
                self.report(where, f'"{key}" is {value!r}', why)

    def node(self, node, where, leaf_only=False):
        if not isinstance(node, dict):
            self.report(where, f'expected a component object, got {type(node).__name__}', 'write {"<component>": …}')
            return
        kind = kind_of(node)
        if kind is None:
            self.report(where, f'the first key {next(iter(node), None)!r} is not a component',
                        'start the node with its component key, then its properties; spec.md lists the components')
            return
        if leaf_only and kind not in LEAVES:
            self.report(where, f'"{kind}" cannot sit inside a cell', 'use a leaf component such as link, button or status')
            return
        if kind in TOUCH_ONLY and not self.profile.touches:
            self.report(where, f'"{kind}" on the pointer canvas {self.profile.name}', 'it exists on touch canvases only: '
                        'remove it, or set "canvas" to a phone profile')
            return
        primary, props = STACKS[kind] if kind in STACKS else LEAVES[kind][1:3]
        value = node[kind]
        here = f'{where} {kind}' + (f' {quote(value, 32)}' if isinstance(value, str) and primary == 'text' else '')
        self.props(node, {**COMMON, **props, kind: primary}, here)
        for key in REQUIRED.get(kind, ()):
            if key not in node:
                self.report(here, f'"{key}" is missing', f'{kind} needs "{key}"')
        if 'links' in node and 'ref' not in node:
            self.report(here, '"links" without "ref"', 'only a referenced element performs a link: add "ref"')
        if 'name' in node:
            self.names.add(str(node['name']))
        for key in ('for', 'anchor'):
            if key in node and key in props:
                self.wanted.append((here, key, str(node[key])))
        if kind == 'popover' and 'anchor' not in node:
            self.report(here, '"anchor" is missing', 'name the node the popover opens from')
        if kind == 'choices' and self.surface != 'dialog':
            self.report(here, 'choices outside a dialog', 'set the buttons in a row or a column: only the choices of a dialog are drawn '
                        'the way the platform draws them')
        elif kind == 'choices' and isinstance(value, list) and not (value and all(isinstance(child, dict) and kind_of(child) == 'button' for child in value)):
            self.report(here, 'holds something other than buttons', 'list one button or more, the choice that loses nothing last and "primary"')
        if kind == 'grid' and not (isinstance(node.get('columns'), int) and node['columns'] > 0):
            self.report(here, '"columns" is missing or not a positive whole number', 'say how many cells go on a line')
        if primary == 'nodes' and isinstance(value, list):
            for i, child in enumerate(value):
                self.node(child, f'{here} › {i + 1}')
        elif kind == 'table' and isinstance(value, list):
            self.table(node, here)
        elif kind == 'kv' and complaint(primary, value) is None:
            for key, cell in value:
                self.cell(cell, f'{here} › {quote(key, 24)}')
        elif kind == 'list' and isinstance(value, list):
            for i, row in enumerate(value):
                if isinstance(row, dict) and isinstance(row.get('trail'), dict):
                    self.node(row['trail'], f'{here} › row {i + 1} › trail', leaf_only=True)
                elif isinstance(row, dict) and row.get('trail') is not None and not _text(row['trail']):
                    self.report(f'{here} › row {i + 1}', f'trail {row["trail"]!r}', 'use text or a leaf component such as status or toggle')
            at = (node.get('swiped') or {}).get('row') if isinstance(node.get('swiped'), dict) else None
            for position in [at] if isinstance(at, int) else []:
                if not 0 <= position < len(value):
                    self.report(here, f'"swiped" names row {position}, and the list has {len(value)} rows', 'rows count from 0')
        elif kind == 'tabs' and isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    self.props(item, TAB_ITEM, f'{here} › tab')
                    if 't' not in item:
                        self.report(f'{here} › tab', '"t" is missing', 'a tab object needs its label in "t"')
                elif not _text(item):
                    self.report(f'{here} › tab', f'{item!r} is not a label', 'use text or {"t": …}')

    def cell(self, cell, where):
        if isinstance(cell, dict) and 't' in cell:
            self.props(cell, RICH_CELL, where)
        elif isinstance(cell, dict):
            self.node(cell, where, leaf_only=True)
        elif cell is not None and not _text(cell):
            self.report(where, f'{cell!r} is not a cell', 'use text, {"t": …, "b": …} or a leaf component')

    def table(self, node, here):
        columns, rows = node['table'], node.get('rows', [])
        for j, col in enumerate(columns):
            if isinstance(col, dict):
                self.props(col, COLUMN, f'{here} › column {j + 1}')
            elif not _text(col):
                self.report(f'{here} › column {j + 1}', f'{col!r} is not a column', 'use a head text or {"head": …, "w": …}')
        if not isinstance(rows, list):
            return
        for r, row in enumerate(rows):
            if not isinstance(row, list) or len(row) > len(columns):
                self.report(f'{here} › row {r + 1}', f'expected a list of at most {len(columns)} cells', 'one cell per column')
                continue
            for j, cell in enumerate(row):
                self.cell(cell, f'{here} › row {r + 1} › cell {j + 1}')
        for e in node.get('elements', []) if isinstance(node.get('elements'), list) else []:
            parts = [k for k in ('row', 'col', 'cell') if k in e] if isinstance(e, dict) else []
            if len(parts) != 1 or not _text(e.get('ref')):
                self.report(f'{here} › elements', f'{e!r} is not an element entry',
                            'use {"ref": …, "row": r}, {"col": c} or {"cell": [r, c]}')
                continue
            at = e[parts[0]]
            r, j = at if parts[0] == 'cell' and isinstance(at, list) and len(at) == 2 else (at, at)
            inside = (isinstance(r, int) and 0 <= r < len(rows) or parts[0] == 'col') and \
                     (isinstance(j, int) and 0 <= j < len(columns) or parts[0] == 'row')
            if not inside:
                self.report(f'{here} › elements', f'{quote(e["ref"])} points outside the table '
                            f'({len(rows)} rows, {len(columns)} columns)', 'rows and columns count from 0')


TOAST = {'toast': 'text', 'action': 'map'}
TOAST_ACTION = {'t': 'text', 'ref': 'text', 'links': 'texts'}


def check(screen, report, profile):
    """Validate every zone's tree and the overlay of a resolved screen. `report(where,
    detail, fix)` receives each complaint. `profile` is the canvas the screen is drawn on."""
    walk = _Check(report, profile, screen.get('surface', 'page'))
    for zone, root in screen['content'].items():
        nodes = root if isinstance(root, list) else [] if root is None else [root]
        for i, node in enumerate(nodes):
            walk.node(node, f'zone {quote(zone)} › {i + 1}')
    for i, item in enumerate(screen.get('overlay') or []):
        walk.props(item, TOAST, f'overlay › {i + 1}')
        action = item.get('action')
        if isinstance(action, dict):
            walk.props(action, TOAST_ACTION, f'overlay › {i + 1} › action')
            if 't' not in action or ('links' in action) != ('ref' in action):
                report(f'overlay › {i + 1} › action', 'needs "t", and "ref" with "links" when it leads somewhere',
                       'write {"t": "<label>", "ref": "<key>", "links": ["<link label>"]}')
    names = walk.names
    for where, key, name in walk.wanted:
        if name not in names:
            report(where, f'"{key}" names {quote(name)}, which no node on this screen is called',
                   'set "name" on the node it refers to')
    target = (screen.get('scroll') or {}).get('to') if isinstance(screen.get('scroll'), dict) else None
    if target is not None and target not in names:
        report('scroll', f'"to" names {quote(target)}, which no node on this screen is called',
               'set "name" on the node the screen is scrolled to')

