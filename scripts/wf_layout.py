"""Layout: zones, and stacks that place measured components inside them.

A zone's content is a tree of stacks (row, col, grid, panel) with leaf components at the
tips. Nothing carries coordinates: a row places children left to right on a shared
baseline, a col top to bottom, and each child is as wide as it measures unless "w" says
otherwise. Two escapes leave the flow: "at" places a node at an offset inside its zone,
and a popover hangs from a named node.

Zones come in two models. Rectangles are percentages of their area. Bands are stacked top
to bottom: on a page one band fills the room the others leave and scrolls, while a bottom
sheet and a dialog are as tall as their bands. The area is what the canvas profile leaves
an app: the canvas inside the system insets and above the keyboard, or the panel of a
sheet or dialog. Gaps and margins come from the profile too, so no size is written here.
"""
import contextlib
import math

import wf_canvas
from wf_canvas import Canvas
from wf_checks import quote
from wf_components import BARS, LEAVES, TOUCH_FILLS, Box, choice, toast
from wf_tokens import GRABBER, GREY, HAIR, RULE

GRID_GAP, POPOVER_PAD, POPOVER_W, POPOVER_DROP = 6, 12, 240, 4

# Stack vocabulary, in the same shape as wf_components.LEAVES: primary kind, then properties.
STACKS = {
    'row': ('nodes', {'gap': 'num', 'align': ('baseline', 'top', 'center', 'bottom'), 'overflow': ('scroll',)}),
    'col': ('nodes', {'gap': 'num', 'align': ('start', 'center', 'end')}),
    'grid': ('nodes', {'columns': 'num', 'gap': 'num'}),
    'panel': ('nodes', {'title': 'text', 'pad': 'num', 'gap': 'num', 'h': 'num', 'edge': ('box', 'none'),
                        'fill': ('soft', 'sel')}),
    'popover': ('nodes', {'anchor': 'text', 'side': ('start', 'end'), 'pad': 'num', 'gap': 'num'}),
    'choices': ('nodes', {}),
    'rule': (('hair', 'rule', 'line'), {}),
    'spacer': ('space', {}),
}
FILLS = {'row', 'col', 'grid', 'panel', 'choices'} | {name for name, leaf in LEAVES.items() if leaf.fill}


def kind_of(node):
    """The stack or component a node is. Its first key says so: property names such as
    "label" or "icon" are also components, and only position tells the two apart."""
    first = next(iter(node), None)
    return first if first in STACKS or first in LEAVES else None


def floats(node):
    return 'at' in node or 'popover' in node


class _Pass:
    """One zone being laid out: the canvas for problems and sizes, and the nodes that left the flow."""

    def __init__(self, canvas):
        self.canvas = canvas
        self.p = canvas.p
        self.floating = []

    def flow(self, nodes):
        self.floating += [n for n in nodes if floats(n)]
        return [n for n in nodes if not floats(n)]


def _wish(node, inner, touch=False):
    """The width a node asks of its stack: a number, 'fill', or None to hug its content."""
    w = node.get('w')
    if isinstance(w, (int, float)):
        return w
    if isinstance(w, str) and w.endswith('%'):
        return inner * float(w[:-1]) / 100
    if w == 'hug':
        return None
    return 'fill' if w == 'fill' or kind_of(node) in FILLS or touch and kind_of(node) in TOUCH_FILLS else None


def _called(kind, kids):
    """Name a stack by its first child, so a message points at one stack among many."""
    first = next((k for k in kids if kind_of(k) in LEAVES), None)
    if first is None:
        return f'{kind} of {len(kids)}'
    return f'{kind} of {len(kids)} starting with {kind_of(first)} {quote(first[kind_of(first)], 32)}'


def build(node, room, exact, lay, height=None, leaf=None):
    """Measure a node. Named and referenced nodes record their box when painted. `leaf`
    draws the node in place of its component's own builder."""
    kind = kind_of(node)
    if kind == 'button' and lay.canvas.surface == 'dialog' and not (node.get('links') or node.get('dismiss') or node.get('disabled')):
        lay.canvas.problem('untargeted_choice', f'button {quote(node["button"])}',
                           'a choice in a dialog performs no link and is not marked as dismissing')
    if kind in LEAVES:
        box = (leaf or LEAVES[kind].build)(node, room, exact, lay.canvas)
    else:
        box = {'row': _row, 'col': _col, 'grid': _grid, 'panel': _panel, 'choices': _choices}[kind](node, room, exact, lay, height)
    name, ref = node.get('name'), node.get('ref')
    if name or ref:
        inner = box.paint

        def paint(c, x, y):
            inner(c, x, y)
            if name:
                c.named[name] = (x, y, box.w, box.h)
            if ref:
                c.element(ref, (x, y, box.w, box.h), node.get('links', ()))
        box.paint = paint
    return box


def _row(n, room, exact, lay, height):
    kids, gap = lay.flow(n['row']), n.get('gap', lay.p.row_gap)
    boxes, pending = [], []
    for i, kid in enumerate(kids):
        wish = _wish(kid, room, lay.p.touches)
        shares = exact and ('spacer' in kid and kid['spacer'] == 'fill' or 'spacer' not in kid and wish == 'fill')
        if 'rule' in kid:
            boxes.append(Box(1, 0, None, None))
        elif shares:
            boxes.append(None)
            pending.append(i)
        elif 'spacer' in kid:       # in a hugging row there is no spare width for a fill to take
            boxes.append(Box(0 if kid['spacer'] == 'fill' else kid['spacer'], 0, None, None))
        else:
            fixed = wish not in (None, 'fill')
            boxes.append(build(kid, wish if fixed else room, fixed, lay))
    taken = gap * (len(kids) - 1) + sum(b.w for b in boxes if b)
    runs = n.get('overflow') == 'scroll'        # the row scrolls sideways: it runs on to the edge of the frame, which cuts it
    if taken > room + 0.5 and not runs:
        lay.canvas.problem('zone_overflow', _called('row', kids), f'content {taken:.0f}px, room {room:.0f}px',
                           'shorten or remove an item, or move one to a second row')
    share = max(room - taken, 0) / len(pending) if pending else 0
    for i in pending:
        boxes[i] = Box(share, 0, None, None) if 'spacer' in kids[i] else build(kids[i], share, True, lay)
    cards = [i for i, kid in enumerate(kids) if kind_of(kid) == 'panel' and 'h' not in kid]
    if len(cards) > 1:      # panels side by side read as one band of cards, so they share a height
        tallest = max(boxes[i].h for i in cards)
        for i in cards:
            boxes[i] = build({**kids[i], 'h': tallest}, boxes[i].w, True, lay)

    based = [b for b in boxes if b.base is not None]
    ascent = max((b.base for b in based), default=0)
    align = n.get('align', 'baseline')
    line = ascent + max((b.h - b.base for b in based), default=0) if align == 'baseline' else 0
    h = max([line] + [b.h for b in boxes])

    def top(b):
        if align == 'baseline' and b.base is not None:
            return (h - line) / 2 + ascent - b.base
        return {'top': 0, 'bottom': h - b.h}.get(align, (h - b.h) / 2)

    def place(c, x, y):
        at = x
        for kid, b in zip(kids, boxes):
            if 'rule' in kid:
                c.line(at + 0.5, y, at + 0.5, y + h, GREY[kid['rule']])
            elif b.paint:
                b.paint(c, at, y + top(b))
            at += b.w + gap

    def paint(c, x, y):
        if not runs:
            return place(c, x, y)
        edge = c.span[2] + c.span[3] if c.span else x + room       # past the padding of its band, to the edge of the frame
        with c.running(x - 1, y - 1, edge - x + 1, h + 2):
            place(c, x, y)
    return Box(room if exact or runs else taken, h, (h - line) / 2 + ascent if based else None, paint)


def _gaps(kids, n, p):
    """The gap after each child of a column. A column that names no gap takes the profile's
    rhythm: a label stands close to what it names and apart from what came before, and a
    rule keeps its own distance. On a profile that sets none of these every gap is the same."""
    if 'gap' in n:
        return [n['gap']] * len(kids)

    def between(a, b):
        if kind_of(a) == 'label':
            return p.label_gap
        if kind_of(b) == 'label':
            return p.group_gap
        return p.rule_gap if 'rule' in a or 'rule' in b else p.col_gap
    return [between(a, b) for a, b in zip(kids, kids[1:])] + [0]


def _col(n, room, exact, lay, height):
    kids, align = lay.flow(n['col']), n.get('align', 'start')
    gaps = _gaps(kids, n, lay.p)
    boxes, springs, stretch = [], [], []
    for i, kid in enumerate(kids):
        wish = _wish(kid, room, lay.p.touches)
        if 'rule' in kid:
            boxes.append(Box(0, 1, None, None))
        elif 'spacer' in kid:
            boxes.append(Box(0, 0 if kid['spacer'] == 'fill' else kid['spacer'], None, None))
            if kid['spacer'] == 'fill':
                springs.append(i)
        elif wish is None or wish == 'fill' and not exact:
            box = build(kid, room, False, lay)
            if box.w > room + 0.5:
                lay.canvas.problem('zone_overflow', kind_of(kid), f'content {box.w:.0f}px wide, room {room:.0f}px',
                                   'shorten it or give its column more width')
            boxes.append(box)
            stretch += [i] if wish == 'fill' else []
        else:
            boxes.append(build(kid, room if wish == 'fill' else wish, True, lay))
    w = room if exact else max([b.w for b in boxes] + [0])
    for i in stretch:           # a hugging column is as wide as its widest child; the rest stretch to it
        boxes[i] = build(kids[i], w, True, lay)
    content = sum(b.h for b in boxes) + sum(gaps[:-1])
    if springs:
        if height is None:
            lay.canvas.problem('spec', 'spacer "fill"', 'this column has no fixed height to fill',
                               'use it at the top level of a zone or in a panel with "h"')
        else:
            for i in springs:
                boxes[i].h = max(height - content, 0) / len(springs)
    h = sum(b.h for b in boxes) + sum(gaps[:-1])
    first = next((i for i, b in enumerate(boxes) if b.base is not None), None)
    base = None if first is None else sum(b.h for b in boxes[:first]) + sum(gaps[:first]) + boxes[first].base

    def paint(c, x, y):
        at = y
        for kid, b, gap in zip(kids, boxes, gaps):
            if 'rule' in kid:
                c.line(x, at + 0.5, x + w, at + 0.5, GREY[kid['rule']])
            elif b.paint:
                b.paint(c, x + {'center': (w - b.w) / 2, 'end': w - b.w}.get(align, 0), at)
            at += b.h + gap
    return Box(w, h, base, paint)


def _grid(n, room, exact, lay, height):
    """Equal cells, `columns` to a line. A hugging grid sizes every cell to its widest child."""
    kids, columns, gap = lay.flow(n['grid']), int(n['columns']), n.get('gap', GRID_GAP)
    if exact:
        cell = (room - gap * (columns - 1)) / columns
    else:
        cell = max([build(k, room, False, lay).w for k in kids] + [0])
    boxes = [build(k, cell, True, lay) for k in kids]
    lines = [boxes[i:i + columns] for i in range(0, len(boxes), columns)]
    heights = [max(b.h for b in line) for line in lines]

    def paint(c, x, y):
        at = y
        for line, line_h in zip(lines, heights):
            for j, b in enumerate(line):
                b.paint(c, x + j * (cell + gap), at + (line_h - b.h) / 2)
            at += line_h + gap
    w = room if exact else columns * cell + gap * (columns - 1)
    return Box(w, sum(heights) + gap * max(len(lines) - 1, 0), lines[0][0].base if lines else None, paint)


def _panel(n, room, exact, lay, height):
    """A group with its own padding: outlined for a self-contained summary, or bare."""
    pad, fixed = n.get('pad', lay.p.panel_pad), n.get('h')
    kids = ([{'label': n['title']}] if n.get('title') else []) + list(n['panel'])
    body = _col({'col': kids, **({'gap': n['gap']} if 'gap' in n else {})}, room - 2 * pad, exact, lay,
                None if fixed is None else fixed - 2 * pad)
    w, h = (room if exact else body.w + 2 * pad), (fixed or body.h + 2 * pad)
    if body.h > h - 2 * pad + 0.5:
        lay.canvas.problem('zone_overflow', 'panel', f'content {body.h:.0f}px tall, room {h - 2 * pad:.0f}px',
                           'remove content or raise "h"')
    fill = GREY[n['fill']] if n.get('fill') else None

    def paint(c, x, y):
        if fill or n.get('edge', 'box') == 'box':
            c.rect(x, y, w, h, fill, HAIR if n.get('edge', 'box') == 'box' else None)
        with c.on_fill(fill):
            body.paint(c, x + pad, y + pad)
    return Box(w, h, None if body.base is None else pad + body.base, paint)


def _choices(n, room, exact, lay, height):
    """The choices of a dialog, set the way the platform of the canvas sets them. Where the
    profile names text choices they stand on one line at the trailing end, the last one at
    the edge, and each takes a line of its own when one line does not hold them. On every
    other canvas they are buttons: two side by side when both labels have room, otherwise
    one under another at full width."""
    kids, p = lay.flow(n['choices']), lay.p
    form = p.dialog.get('choices')
    if not form:
        wide = [{**kid, 'w': 'fill'} for kid in kids]
        share = (room - p.row_gap) / 2
        beside = len(kids) == 2 and all(LEAVES['button'].build(kid, room, False, lay.canvas).w <= share + 0.5 for kid in kids)
        return (_row if beside else _col)({'row' if beside else 'col': wide}, room, True, lay, height)
    boxes = [build(kid, room, False, lay, leaf=choice) for kid in kids]
    taken = sum(b.w for b in boxes) + form['gap'] * (len(boxes) - 1)
    one = taken <= room + 0.5
    w = room if exact else taken if one else max([b.w for b in boxes] + [0])
    if not one and max([b.w for b in boxes] + [0]) > room + 0.5:
        lay.canvas.problem('zone_overflow', _called('choices', kids), f'a choice is {max(b.w for b in boxes):.0f}px wide, room {room:.0f}px',
                           'shorten its label: it says what the choice does in two or three words')

    def paint(c, x, y):
        at = x + w - taken if one else y
        for b in boxes:
            b.paint(c, *((at, y) if one else (x + w - b.w, at)))
            at += b.w + form['gap'] if one else b.h
    return Box(w, max([b.h for b in boxes] + [0]) if one else sum(b.h for b in boxes), boxes[0].base if boxes else None, paint)


def _float(node, lay, origin, inner_w):
    """Paint a node that left the flow: at its offset, or hanging from its anchor."""
    c, (ox, oy) = lay.canvas, origin
    if 'at' in node:
        dx, dy = node['at']
        plain = {k: v for k, v in node.items() if k != 'at'}
        wish = _wish(plain, inner_w - dx, lay.p.touches)
        box = build(plain, inner_w - dx if wish in (None, 'fill') else wish, wish is not None, lay)
        box.paint(c, ox + dx, oy + dy)
        return
    anchor = c.named.get(node['anchor'])
    if anchor is None:
        c.problem('spec', f'popover anchor "{node["anchor"]}"', 'no painted node has this name',
                  'name the node the popover opens from, in the same zone and before the popover')
        return
    ax, ay, aw, ah = anchor
    w, pad = node.get('w', POPOVER_W), node.get('pad', POPOVER_PAD)
    body = _col({'col': node['popover'], **({'gap': node['gap']} if 'gap' in node else {})}, w - 2 * pad, True, lay, None)
    x, y = (ax + aw - w if node.get('side') == 'end' else ax), ay + ah + POPOVER_DROP
    cx0, cy0, cx1, cy1 = c.clip
    if x < cx0 or x + w > cx1 or y + body.h + 2 * pad > cy1:
        c.problem('control_bounds', f'popover at {quote(node["anchor"])}',
                  f'box x {x:.0f}–{x + w:.0f}, y {y:.0f}–{y + body.h + 2 * pad:.0f}; '
                  f'allowed x {cx0:.0f}–{cx1:.0f}, y up to {cy1:.0f}',
                  'anchor it higher, set "side": "end", or shorten its content')
    c.cover(x, y, w, body.h + 2 * pad)
    body.paint(c, x + pad, y + pad)
    if node.get('ref'):
        c.element(node['ref'], (x, y, w, body.h + 2 * pad), node.get('links', ()))


def zone_box(zone, area):
    """A zone's rect in frame units, inside its area. Both edges are rounded, so neighbouring zones meet exactly."""
    ax, ay, aw, ah = area
    x, y, w, h = zone['rect']
    x0, y0 = ax + round(aw * x / 100), ay + round(ah * y / 100)
    return x0, y0, ax + round(aw * (x + w) / 100) - x0, ay + round(ah * (y + h) / 100) - y0


def _only(content, kinds):
    """True when a zone's content is nothing but components of these kinds."""
    nodes = content if isinstance(content, list) else [] if content is None else [content]
    return bool(nodes) and all(kind_of(node) in kinds for node in nodes)


class _Zone:
    """One zone measured for a width: its content box, its padding, the nodes that left the flow."""

    def __init__(self, zone, content, c, width, height=None, pads=None):
        """`pads` is the padding above and below that the surface gives its bands, when the zone names none."""
        self.zone = zone
        pad = zone.get('pad', [0, 0] if _only(content, BARS) else c.p.margin)      # a bar reaches the edges of its band
        pad_v, self.pad_h = pad if isinstance(pad, list) else (pad, pad)
        self.pad_top, self.pad_bottom = (pad_v, pad_v) if 'pad' in zone or pads is None or _only(content, BARS) else pads
        nodes = [node for node in (content if isinstance(content, list) else [content] if content else []) if not floats(node)]
        if c.p.touches and 'pad' not in zone and 'rect' not in zone and nodes:
            # a list draws its rows to the edges of its band: padding before its first row or after its last would read as a gap in the list
            self.pad_top = 0 if kind_of(nodes[0]) == 'list' else self.pad_top
            self.pad_bottom = 0 if kind_of(nodes[-1]) == 'list' else self.pad_bottom
        self.pad_v = self.pad_top + self.pad_bottom
        self.inner_w, self.lay, self.box = width - 2 * self.pad_h, _Pass(c), None
        if content is not None:
            c.zone = zone['key']
            root = content if isinstance(content, dict) else {'col': content}
            self.box = build(root, self.inner_w, True, self.lay, None if height is None else height - self.pad_v)
            c.zone = ''

    @property
    def natural(self):
        """The height the content asks for, padding included; an empty zone asks for none."""
        return 0 if self.box is None else self.box.h + self.pad_v

    def overflow(self, c, h, fix=None):
        if self.box is not None and self.box.h > h - self.pad_v + 0.5:
            c.zone = self.zone['key']
            c.problem('zone_overflow', 'content', f'content {self.box.h:.0f}px tall, room {h - self.pad_v:.0f}px', fix)
            c.zone = ''

    def paint(self, c, x, y, w, h, scrolled=None):
        """Fill and edges, then the content. `scrolled` draws the content through the zone
        as a window, moved up by that much. Returns the nodes to paint after every zone."""
        zone = self.zone
        c.zone, c.span = zone['key'], (x + self.pad_h, self.inner_w, x, w)
        if zone.get('fill'):
            c.rect(x, y, w, h, GREY[zone['fill']], None)
        edges = zone.get('edge', [])
        for side in [edges] if isinstance(edges, str) else edges:
            x1, y1, x2, y2 = {'top': (x, y, x + w, y), 'bottom': (x, y + h, x + w, y + h),
                              'left': (x, y, x, y + h), 'right': (x + w, y, x + w, y + h)}[side]
            c.line(x1, y1, x2, y2, RULE)
        if self.box is not None:
            inner_h = h - self.pad_v
            drop = {'center': (inner_h - self.box.h) / 2, 'bottom': inner_h - self.box.h}.get(zone.get('align'), 0)
            with c.on_fill(zone.get('fill')), c.window(x, y, w, h) if scrolled is not None else contextlib.nullcontext():
                self.box.paint(c, x + self.pad_h, y + self.pad_top + (drop if scrolled is None else -scrolled))
        c.zone, c.span = '', None
        origin, window = (x + self.pad_h, y + self.pad_top - (scrolled or 0)), (x, y, w, h) if scrolled is not None else None
        return [(self, node, origin, window) for node in self.lay.floating]


def _paint(c, placed):
    """Paint zones at their boxes, then the nodes that left the flow, so nothing is drawn over those."""
    floating = []
    for zone, box, scrolled in placed:
        floating += zone.paint(c, *box, scrolled)
    for zone, node, origin, window in floating:
        c.zone, zone.lay.canvas = zone.zone['key'], c
        with c.on_fill(zone.zone.get('fill') and 'at' in node), c.window(*window) if window else contextlib.nullcontext():
            _float(node, zone.lay, origin, zone.inner_w)
    c.zone = ''


def _finish(c, screen, toasts, chrome, fold=None):
    """What lies over the zones: toasts, then what the system draws."""
    p = c.p
    c.clip = (0, 0, p.width, c.height)
    x, y, w = toasts
    for item in screen.get('overlay') or ():
        toast(item, c, x, y, w)
        y -= max(p.control, p.touch) + 8
    board = screen.get('keyboard')
    if board:
        wf_canvas.keyboard(c, board['type'], str(board['return']), board)
    if fold is not None:
        wf_canvas.fold_mark(c, fold)
    if chrome:
        wf_canvas.system_bars(c)


class Drawing:
    """A screen laid out and painted.

    view     the canvas of the frame: what the glass shows
    under    the dimmed screen a sheet or a dialog opens over, with `panel` the surface's box
    full     the full-length canvas of a screen that scrolls, with `fold` where the first screen ends
    whole    the canvas that holds every element of the screen: `full` when the content is longer
             than the view, else `view`
    scrolls  key of the band that scrolls, when the content is longer than the view
    """

    def __init__(self, view, under=None, panel=None):
        self.view, self.under, self.panel = view, under, panel
        self.full = self.fold = self.scrolls = None
        self.whole = view

    @property
    def problems(self):
        """Measuring problems are on the view; painting problems on the canvas that holds everything."""
        found = list(self.view.problems)
        if self.whole is not self.view:
            found += self.whole.problems
        return found + self.whole.overlaps()


def _canvas(screen, profile, clip, height=None):
    c = Canvas(screen['id'], profile, clip, height)
    c.surface, c.app = screen.get('surface', 'page'), screen.get('app', {})
    return c


def draw(screen, profile, base=None, chrome=True):
    """Lay a resolved screen out and paint it. `base` is the resolved screen it opens over."""
    p = profile
    under = draw(base, p, chrome=False).view if base is not None else None
    board = (screen.get('keyboard') or {}).get('type')
    sx0, sy0, sx1, sy1 = p.safe(board)
    zones, content = screen['zones'], screen['content']
    banded = bool(zones) and 'rect' not in zones[0]
    surface = screen.get('surface', 'page') if base is not None else 'page'
    side = surface == 'sheet' and p.sheet['anchor'] == 'right'
    if banded and surface != 'page' and not side:
        return _hug(screen, p, under, surface, board, chrome)
    panel = p.sheet_box() if side else None
    x, y, w, h = (panel[0], max(panel[1], sy0), panel[2], min(panel[1] + panel[3], sy1) - max(panel[1], sy0)) if side \
        else (sx0, sy0, sx1 - sx0, sy1 - sy0)
    view = _canvas(screen, p, (x, y, x + w, y + h))
    out = Drawing(view, under, panel)
    toasts = (x + p.margin[1], y + h - 8, w - 2 * p.margin[1])
    if not banded:
        placed = []
        for zone in zones:
            box = zone_box(zone, (x, y, w, h))
            placed.append((_Zone(zone, content.get(zone['key']), view, box[2], box[3]), box, None))
            placed[-1][0].overflow(view, box[3])
        _paint(view, placed)
        _finish(view, screen, toasts, chrome)
        return out

    # bands: the fixed ones are measured first, the fill band takes what they leave
    kept = [zone for zone in zones if not (board and _only(content.get(zone['key']), ('tabbar',)))]    # the keyboard covers a tab bar
    fills = [zone for zone in kept if zone.get('h') == 'fill']
    if len(fills) != 1:
        view.problem('spec', 'zones', f'{len(fills)} bands have "h": "fill"', 'give it to exactly one band: the one that takes '
                     'the room the others leave, and scrolls when its content is longer')
        return out
    measured = {zone['key']: _Zone(zone, content.get(zone['key']), view, w, zone['h'] if isinstance(zone.get('h'), (int, float)) else None)
                for zone in kept if zone is not fills[0]}
    heights = {key: kept_zone.zone['h'] if isinstance(kept_zone.zone.get('h'), (int, float)) else kept_zone.natural
               for key, kept_zone in measured.items()}
    for key, zone in measured.items():
        zone.overflow(view, heights[key], 'remove content, or let the band hug it')
    at = kept.index(fills[0])
    above, below = [zone['key'] for zone in kept[:at]], [zone['key'] for zone in kept[at + 1:]]
    room = h - sum(heights.values())
    if room < p.row:
        view.problem('zone_overflow', 'zones', f'the fixed bands take {sum(heights.values()):.0f}px of {h:.0f}px, '
                     f'leaving {max(room, 0):.0f}px to the band that fills', 'make a fixed band shorter, or move a part of it into the band that scrolls')
        return out
    fill = _Zone(fills[0], content.get(fills[0]['key']), view, w, room)
    long = fill.natural > room + 0.5
    top = y + sum(heights[key] for key in above)

    def place(fill_h, scrolled):
        placed, at_y = [], y
        for key in above:
            placed.append((measured[key], (x, at_y, w, heights[key]), None))
            at_y += heights[key]
        placed.append((fill, (x, at_y, w, fill_h), scrolled))
        at_y += fill_h
        for key in below:
            placed.append((measured[key], (x, at_y, w, heights[key]), None))
            at_y += heights[key]
        return placed

    scrolled = None
    if long:
        if not (screen.get('scroll') or board):
            fill.overflow(view, room, 'remove or shorten content, or set "scroll": true on the screen if this band scrolls')
        grown = math.ceil(fill.natural - room)      # whole units, so the long frame has a whole height
        whole = _canvas(screen, p, (x, y, x + w, y + h + grown), p.height + grown)
        _paint(whole, place(room + grown, None))
        out.whole, out.scrolls, out.fold = whole, fills[0]['key'], top + room
        if screen.get('scroll') and not board and not screen.get('overlay'):     # a keyboard or a toast is one moment: no long frame
            _finish(whole, screen, toasts, chrome, out.fold)
            out.full = whole
        scrolled = min(_offset(screen, whole, top + fill.pad_top, top + room, bool(board)), grown)
    _paint(view, place(room, scrolled))
    _finish(view, screen, (toasts[0], top + room - 8, toasts[2]), chrome)
    return out


def _offset(screen, whole, top, bottom, typing):
    """How far the scrolling band is moved up: to the node the screen names, or as far as
    brings the focused field above the keyboard."""
    to = (screen.get('scroll') or {}).get('to') if isinstance(screen.get('scroll'), dict) else None
    if to is not None and to in whole.named:
        return max(whole.named[to][1] - top, 0)
    if typing and whole.focused:
        _, fy, _, fh, _ = whole.focused[0]
        return max(fy + fh + whole.p.margin[0] - bottom, 0)
    return 0


def _hug(screen, p, under, surface, board, chrome):
    """A bottom sheet or a dialog: a panel as tall as its bands, over the dimmed screen."""
    zones, content = screen['zones'], screen['content']
    sx0, sy0, sx1, sy1 = p.safe(board)
    width = p.width if surface == 'sheet' else min(p.dialog['width'], p.width - 2 * p.margin[1])
    view = _canvas(screen, p, (sx0, sy0, sx1, sy1))
    # One padding between the bands of a surface and round them: under a band, and above the first. A sheet's grabber row stands for most of that.
    pad = p.surface_pad
    above = lambda i: 0 if i else pad - GRABBER + 8 if surface == 'sheet' else pad
    measured = [_Zone(zone, content.get(zone['key']), view, width, zone['h'] if isinstance(zone.get('h'), (int, float)) else None,
                      None if pad is None else (above(i), pad))
                for i, zone in enumerate(zones)]
    heights = [zone.zone['h'] if isinstance(zone.zone.get('h'), (int, float)) else zone.natural for zone in measured]
    if any(zone.get('h') == 'fill' for zone in zones):
        view.problem('spec', 'zones', f'a band of a {surface} has "h": "fill"', f'a {surface} is as tall as its content: use "hug" or a number')
    for zone, height in zip(measured, heights):
        zone.overflow(view, height, 'remove content, or let the band hug it')
    total = sum(heights)
    if surface == 'sheet':
        x, top = 0, sy1 - total - GRABBER
        highest = sy0 if board else max(sy0, p.height * (1 - p.sheet['max'] / 100))
        panel, at_y = (0, top, p.width, p.height - top), top + GRABBER
        wf_canvas.grabber(view, 0, top, p.width)
    else:
        x, top = (p.width - width) / 2, sy0 + (sy1 - sy0 - total) / 2
        highest, panel, at_y = sy0 + 24, (x, top, width, total), top
    if top < highest - 0.5:
        view.problem('zone_overflow', surface, f'{total + (GRABBER if surface == "sheet" else 0):.0f}px tall, '
                     f'room {sy1 - highest:.0f}px' + (' above the keyboard' if board else ''),
                     'remove content, or move a part of it to a screen of its own')
    view.clip = (x, top, x + width, sy1)
    placed = []
    for zone, height in zip(measured, heights):
        placed.append((zone, (x, at_y, width, height), None))
        at_y += height
    _paint(view, placed)
    _finish(view, screen, (x + p.margin[1], sy1 - 8, width - 2 * p.margin[1]), chrome)
    return Drawing(view, under, panel)
