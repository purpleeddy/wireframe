"""Leaf components: what a spec node of each type measures and how it is drawn.

Every builder has the same shape: build(node, room, exact, canvas) -> Box. `room` is the
width on offer; with `exact` the component must take all of it, otherwise it reports its
own width. The Box carries the size, the first baseline (rows align on it) and a paint
function, so a component computes its geometry once and draws from the same numbers.
Type sizes, control heights and row heights come from the canvas profile (`c.p`), and
glyph geometry is multiplied by its glyph scale (`c.k`). Whatever a finger or a pointer
acts on records a hit box, which the touch check reads.
"""
from collections import namedtuple

import wf_fonts as fonts
from wf_canvas import ASCENT, CAP_MID, ICONS, STATES, badge, caps, chevron, cross, state_glyph, state_radius, tick
from wf_checks import quote
from wf_tokens import DIS, GREY, HAIR, INK, LINE, MID, MUTE, PAPER, RULE, SEL, SOFT, STROKES

TONES = {'ink': INK, 'mid': MID, 'mute': MUTE, 'dis': DIS}
CELL_PAD = 10
Leaf = namedtuple('Leaf', 'build primary props fill')
TOUCH_ONLY = ('navbar', 'tabbar', 'pull')       # components that exist only on a touch canvas
TOUCH_FILLS = ('segmented',)                    # components that take the width on offer on a touch canvas, as both platforms draw them
TILE = 48                                       # the square at the head of a list row
BARS = ('navbar', 'tabbar')                     # a band that holds only one of these has no padding


class Box:
    __slots__ = ('w', 'h', 'base', 'paint')

    def __init__(self, w, h, base, paint):
        self.w, self.h, self.base, self.paint = w, h, base, paint


def line_metrics(size):
    """Height of one text line and the baseline that centres capitals in it."""
    h = round(size * 1.5)
    return h, h / 2 + size * CAP_MID


def _mid(h, size):
    return h / 2 + size * CAP_MID


def _run(s, size, bold, color, role, owner, mono=False):
    """A single text run as a Box."""
    w = fonts.width(s, size, bold, mono)
    h, base = line_metrics(size)
    return Box(w, h, base, lambda c, x, y: c.text(x, y + base, s, size, bold, color, mono=mono, role=role, owner=owner))


def _q(s):
    return quote(s, 40)


# ---- text ------------------------------------------------------------------
def title(n, room, exact, c):
    return _run(str(n['title']), c.p.title, True, INK, 'line', 'title')


def text(n, room, exact, c):
    s, size, bold, mono = str(n['text']), c.p.size(n.get('size')), n.get('bold', False), n.get('mono', False)
    color, anchor = TONES[n.get('tone', 'ink')], n.get('align', 'start')
    if not exact:
        return _run(s, size, bold, color, 'line', 'text', mono)
    if n.get('trunc'):
        s = fonts.clip(s, room, size, bold, mono)
    h, base = line_metrics(size)
    shift = {'start': 0, 'middle': room / 2, 'end': room}[anchor]
    return Box(room, h, base, lambda c, x, y: c.text(x + shift, y + base, s, size, bold, color, anchor, mono,
                                                     room, 'line', 'text'))


def label(n, room, exact, c):
    s, size = caps(n['label'], c.p)
    return _run(s, size, True, MID, 'label', 'label')


def para(n, room, exact, c):
    s, size, limit = str(n['para']), c.p.size(n.get('size')), n.get('lines', 3)
    color, bold = TONES[n.get('tone', 'ink')], n.get('bold', False)
    lines = fonts.wrap(s, room, size, bold)
    if len(lines) > limit:
        c.problem('para_lines', f'para {_q(s)}', f'{len(lines)} lines at {room:.0f}px, limit {limit}')
    lh, base = line_metrics(size)

    def paint(c, x, y):
        for i, run in enumerate(lines):
            c.text(x, y + base + i * lh, run, size, bold, color, role=None, owner='para')
        c.copy.append(('para', s))
    return Box(room, lh * len(lines), base, paint)


def limit(n, room, exact, c):
    return _run(str(n['limit']), c.p.small, False, MUTE, 'line', 'limit')


def link(n, room, exact, c):
    s, size, bold = str(n['link']), c.p.size(n.get('size')), n.get('bold', False)
    disabled, icon, arrow = n.get('disabled', False), n.get('icon'), n.get('arrow', False)
    k = c.k
    lead = 18 * k if icon else 0
    tw = fonts.width(s, size, bold)
    h, base = line_metrics(size)
    color = DIS if disabled else INK
    w = lead + tw + (11 * k if arrow else 0)

    def paint(c, x, y):
        if icon:
            ICONS[icon](c, x + 7 * k, y + h / 2, color, k)
        c.text(x + lead, y + base, s, size, bold, color, role='label', owner='link')
        if not disabled:
            c.line(x + lead, y + base + 2.5, x + lead + tw, y + base + 2.5, INK, 1)
            c.hit(x, y, w, h, s, soft=True)
        if arrow:
            chevron(c, x + lead + tw + 7 * k, y + h / 2, 'right', 3 * k, color)
    return Box(w, h, base, paint)


def band(n, room, exact, c):
    """A summary line: muted label, bold value, then one clause per cause."""
    name, value, clauses = str(n['band']), n.get('value'), [str(s) for s in n.get('clauses', [])]
    h, gap = c.p.control - 4, 20
    base = _mid(h, c.p.strong)
    parts = [(name, c.p.small, False, MUTE, 'label')]
    parts += [(str(value), c.p.strong, True, INK, 'line')] if value is not None else []
    parts += [(clause, c.p.body, False, INK, 'line') for clause in clauses]
    content = sum(fonts.width(s, size, bold) for s, size, bold, _, _ in parts) + gap * (len(parts) - 1)
    if exact and content > room + 0.5:
        c.problem('text_fit', f'band {_q(name)}', f'content {content:.1f}px, room {room:.1f}px',
                  'drop a clause or shorten one')

    def paint(c, x, y):
        at = x
        for i, (s, size, bold, color, role) in enumerate(parts):
            if i > 1:       # the label and the value read as one; clauses are set apart
                c.line(at - gap / 2, y + 6, at - gap / 2, y + h - 6, RULE)
            at += c.text(at, y + base, s, size, bold, color, role=role, owner='band') + gap
    return Box(room if exact else content, h, base, paint)


# ---- controls --------------------------------------------------------------
def button(n, room, exact, c):
    s, small, icon = str(n['button']), n.get('small', False), n.get('icon')
    h, size = (c.p.control_small, c.p.small) if small else (c.p.control, c.p.body)
    k = c.k
    lead = 18 * k if icon else 0
    tw = fonts.width(s, size, True)
    w = room if exact else tw + lead + (20 if small else 26)
    disabled = n.get('disabled', False)
    solid = (n.get('primary', False) or n.get('selected', False)) and not disabled     # the action to take, or the one chosen
    ink = PAPER if solid else DIS if disabled else INK

    def paint(c, x, y):
        c.rect(x, y, w, h, LINE if solid else PAPER, DIS if disabled else LINE, 1.2)
        tx = x + (w - tw - lead) / 2
        if icon:
            ICONS[icon](c, tx + 6 * k, y + h / 2, ink, k)
        c.text(tx + lead, y + _mid(h, size), s, size, True, ink, room=w - lead - 8, role='label', owner='button')
        c.control(x, y, w, h, s)
        if not disabled:
            c.hit(x, y, w, h, s)
            c.dismisses += bool(n.get('dismiss'))
            if n.get('primary'):
                c.primary.append(((x, y, w, h), c.zone, s))
    return Box(w, h, _mid(h, size), paint)


def choice(n, room, exact, c):
    """A choice of a dialog where the platform sets its choices as text: the label alone,
    bold like every action, in a box as tall as a touch target. The default one is
    underlined at the weight of a selected tab; nothing on this line is filled or outlined."""
    s, p, disabled = str(n['button']), c.p, n.get('disabled', False)
    size, h = p.body, max(p.control, p.touch)
    tw = fonts.width(s, size, True)
    w, base = max(tw + 2 * p.dialog['choices']['pad'], p.touch), _mid(h, size)

    def paint(c, x, y):
        tx = x + (w - tw) / 2
        c.text(tx, y + base, s, size, True, DIS if disabled else INK, role='label', owner='button')
        c.control(x, y, w, h, s)
        if disabled:
            return
        if n.get('primary'):
            c.line(tx, y + base + 6, tx + tw, y + base + 6, LINE, 2)
            c.primary.append(((x, y, w, h), c.zone, s))
        c.hit(x, y, w, h, s)
        c.dismisses += bool(n.get('dismiss'))
    return Box(w, h, base, paint)


def _caption_top(c, name):
    """Room above a control for its caption line, and nothing when it has none. On a touch
    canvas the control starts a label gap under the caption's descenders."""
    if not name:
        return 0
    return round(c.p.small * 1.25) + c.p.label_gap if c.p.touches else c.p.small + 6


def _idle(c):
    """The outline of a text field at rest. On a touch canvas it is lighter than a button's,
    so the heavier outline of the focused field is seen at once."""
    return MUTE if c.p.touches else LINE


def _focus(c, x, y, w, h, caret_x, caret_y, size):
    """Mark the field the keyboard types into: a heavier outline and the caret."""
    c.rect(x, y, w, h, None, INK, 2)
    c.line(caret_x, caret_y - size * 0.6, caret_x, caret_y + size * 0.6, INK, 1.5)
    c.focus(x, y, w, h)


def field(n, room, exact, c):
    value, name, hint, icon = str(n['field']), n.get('label'), n.get('hint'), n.get('icon')
    shown, disabled = value or str(n.get('placeholder', '')), n.get('disabled', False)
    w = room if exact else 200
    top, h, size, small = _caption_top(c, name), c.p.control, c.p.body, c.p.small

    k = c.k

    def paint(c, x, y):
        by = y + top
        if name:
            c.text(x, y + small - 1, name, small, True, MID, role='label', owner='field label')
        c.rect(x, by, w, h, SOFT if disabled else PAPER, DIS if disabled else _idle(c))
        tx = x + 9 * k
        if icon == 'search':
            ICONS['search'](c, x + 14 * k, by + h / 2, MUTE, k)
            tx = x + 28 * k
        trail = 26 * k if icon in ('select', 'date') else 9 * k
        drawn = c.text(tx, by + _mid(h, size), shown, size, False, DIS if disabled else INK if value else MUTE,
                       mono=n.get('mono', False), room=w - (tx - x) - trail, role='data' if value else 'label', owner='field')
        if icon == 'select':
            chevron(c, x + w - 13 * k, by + h / 2, 'down', 3.5 * k, DIS if disabled else LINE)
        if icon == 'date':
            ICONS['calendar'](c, x + w - 14 * k, by + h / 2 + 0.5 * k, DIS if disabled else MID, k)
        if hint:
            c.text(x, by + h + small + 3, hint, small, False, MUTE, role='line', owner='field hint')
        if n.get('focus'):
            _focus(c, x, by, w, h, tx + (drawn + 2 if value else 0), by + h / 2, size)
        c.control(x, by, w, h, name or shown)
        if not disabled:
            c.hit(x, by, w, h, name or shown)
    return Box(w, top + h + (small + 7 if hint else 0), top + _mid(h, size), paint)


def textarea(n, room, exact, c):
    s, name, rows = str(n['textarea']), n.get('label'), n.get('rows', 3)
    shown = s or str(n.get('placeholder', ''))
    size, small = c.p.body, c.p.small
    top, lh = _caption_top(c, name), size + 5
    h = rows * lh + 14
    lines = fonts.wrap(shown, room - 18, size)
    if len(lines) > rows:
        c.problem('para_lines', f'textarea {_q(shown)}', f'{len(lines)} lines at {room - 18:.0f}px, rows {rows}',
                  'shorten the text or raise "rows"')

    def paint(c, x, y):
        by = y + top
        if name:
            c.text(x, y + small - 1, name, small, True, MID, role='label', owner='textarea label')
        c.rect(x, by, room, h, PAPER, _idle(c))
        for i, run in enumerate(lines[:rows]):
            c.text(x + 9, by + lh + 2 + i * lh, run, size, False, INK if s else MUTE, role=None, owner='textarea')
        c.copy.append(('data' if s else 'label', shown))
        c.poly([(x + room - 9, by + h - 3), (x + room - 3, by + h - 9)], stroke=MUTE)
        if n.get('focus'):
            last = lines[:rows][-1] if s and lines else ''
            _focus(c, x, by, room, h, x + 9 + (fonts.width(last, size) + 2 if last else 0),
                   by + lh + 2 + max(len(lines[:rows]) - 1, 0) * lh - size * 0.3, size)
        c.control(x, by, room, h, name or 'textarea')
        c.hit(x, by, room, h, name or 'textarea')
    return Box(room, top + h, top + lh + 2, paint)


def _row_height(c, size):
    """Height of a control that is a mark and its label. On a touch canvas the whole row is
    the target, so it is as tall as one."""
    h = max(round(size * 1.5), c.p.touch)
    return h, _mid(h, size)


def _check(kind):
    def build(n, room, exact, c):
        s, on, disabled = str(n[kind]), n.get('on', False), n.get('disabled', False)
        ink, size, k = (DIS if disabled else LINE), c.p.body, c.k
        h, base = _row_height(c, size)
        w = 12 * k + (8 + fonts.width(s, size) if s else 0)

        def paint(c, x, y):
            cy = y + h / 2
            if kind == 'checkbox':
                c.rect(x, cy - 6 * k, 12 * k, 12 * k, SOFT if disabled else PAPER, ink)
                if on:
                    tick(c, x + 6 * k, cy, 3.4 * k, ink)
            else:
                c.circle(x + 6 * k, cy, 6 * k, SOFT if disabled else PAPER, ink)
                if on:
                    c.circle(x + 6 * k, cy, 3 * k, ink, None, 0)
            if s:
                c.text(x + 12 * k + 8, y + base, s, size, False, DIS if disabled else INK, role='label', owner=kind)
            if not disabled:
                c.hit(x, y, w, h, s or kind)
        return Box(w, h, base, paint)
    return build


def toggle(n, room, exact, c):
    """A switch with its label: the label leads and the switch sits at the far end."""
    s, on, disabled = str(n['toggle']), n.get('on', False), n.get('disabled', False)
    size, k = c.p.body, c.k
    track_w, track_h = (52, 30) if c.p.touches else (24 * k + 12, 12 * k + 8)
    h, base = _row_height(c, size)
    h = max(h, track_h)
    tw = fonts.width(s, size)
    w = room if exact else tw + (12 if s else 0) + track_w
    ink = DIS if disabled else LINE

    def paint(c, x, y):
        if s:
            c.text(x, y + _mid(h, size), s, size, False, DIS if disabled else INK, room=w - track_w - 8,
                   role='label', owner='toggle')
        tx, ty, knob = x + w - track_w, y + (h - track_h) / 2, track_h - 6
        at = tx + (track_w - knob - 3 if on else 3)
        if not c.p.touches:
            c.rect(tx, ty, track_w, track_h, ink if on else SOFT if disabled else PAPER, ink, 1.2)
            c.rect(at, ty + 3, knob, knob, PAPER, ink)
        else:       # a knob with no outline of its own: an outlined square inside an outlined one reads as a check box
            c.rect(tx, ty, track_w, track_h, SOFT if disabled else ink if on else PAPER, ink, 1.2)
            c.rect(at, ty + 3, knob, knob, HAIR if disabled else PAPER if on else RULE, None)
        if not disabled:
            c.hit(x, y, w, h, s or 'toggle')
    return Box(w, h, _mid(h, size), paint)


def _items(raw):
    """Tab items are plain labels or objects that add a ref, links or a disabled flag."""
    return [item if isinstance(item, dict) else {'t': item} for item in raw]


def tabs(n, room, exact, c):
    items, selected, size, gap = _items(n['tabs']), n.get('selected'), c.p.strong, 28
    h = c.p.control + 4
    base = _mid(h - 4, size)

    def paint(c, x, y):
        at = x
        for i, item in enumerate(items):
            s = str(item['t'])
            on = selected == i if isinstance(selected, int) else s == selected
            w = c.text(at, y + base, s, size, on, DIS if item.get('disabled') else INK if on else MID,
                       role='label', owner='tab')
            if on:
                c.line(at, y + h - 1, at + w, y + h - 1, LINE, 2)
            if item.get('ref'):
                c.element(item['ref'], (at - 6, y + 2, w + 12, h - 2), item.get('links', ()))
            if not item.get('disabled'):
                c.hit(at - gap / 2, y, w + gap, h, s)
            at += w + gap
        c.line(x, y + h, x + room, y + h, RULE)
        if at - gap > x + room + 0.5:
            c.problem('text_fit', 'tabs', f'tabs need {at - gap - x:.1f}px, room {room:.1f}px', 'shorten or drop a tab')
    return Box(room, h, base, paint)


def segmented(n, room, exact, c):
    """Mutually exclusive cells joined into one control. On a touch canvas the cells share
    the width on offer when every label has room in its share; `"w": "hug"` keeps them
    as wide as their labels."""
    items, selected, name = [str(s) for s in n['segmented']], str(n.get('selected', '')), n.get('label')
    off, floor, size, h = {str(s) for s in n.get('disabled', [])}, n.get('cell', 0), c.p.small, c.p.control
    widths = [max(floor, fonts.width(s, size, True) + 18) for s in items]
    if exact and c.p.touches and items and max(widths) - 2 <= room / len(items):
        widths = [room / len(items)] * len(items)
    top, small = _caption_top(c, name), c.p.small

    def paint(c, x, y):
        at, by = x, y + top
        if name:
            c.text(x, y + small - 1, name, small, True, MID, role='label', owner='segmented label')
        for s, w in zip(items, widths):
            on = s == selected
            c.rect(at, by, w, h, LINE if on else SOFT if s in off else PAPER, LINE)
            c.text(at + w / 2, by + _mid(h, size), s, size, on, PAPER if on else DIS if s in off else INK,
                   'middle', role='label', owner='segmented')
            if s not in off:
                c.hit(at, by, w, h, s)
            at += w
        c.control(x, by, sum(widths), h, ' / '.join(items))
    return Box(sum(widths), top + h, top + _mid(h, size), paint)


def chip(n, room, exact, c):
    """A small label that tags or filters. `selected` is a filter that is on, drawn like a
    selected segment; `menu` adds the chevron of a chip that opens a choice."""
    s, removable, size = str(n['chip']), n.get('removable', False), c.p.small
    on, menu, off = n.get('selected', False), n.get('menu', False), n.get('disabled', False)
    h, pad = (c.p.control_small, 12) if c.p.touches else (c.p.control_small - 2, 8)
    k = c.k
    w = fonts.width(s, size, on) + 2 * pad + (16 * k if removable else 0) + (10 * k if menu else 0)
    ink = PAPER if on else DIS if off else INK

    def paint(c, x, y):
        c.rect(x, y, w, h, LINE if on else SOFT, DIS if off else LINE)
        c.text(x + pad, y + _mid(h, size), s, size, on, ink, role='label', owner='chip')
        if menu:
            chevron(c, x + w - pad - 3 * k, y + h / 2, 'down', 3 * k, ink)
        if removable:
            cross(c, x + w - 11 * k, y + h / 2, 3 * k, PAPER if on else LINE)
        c.control(x, y, w, h, s)
        if not off:
            c.hit(x, y, w, h, s)
    return Box(w, h, _mid(h, size), paint)


# ---- markers ---------------------------------------------------------------
def status(n, room, exact, c):
    """The only way to draw a state: its glyph and its word together. The glyph is sized by
    the word, so it never stands taller than a capital."""
    s, kind, bold, size = str(n['status']), n['glyph'], n.get('bold', False), c.p.size(n.get('size'))
    color = TONES[n.get('tone', 'mute' if kind == 'na' else 'ink')]
    h, base = line_metrics(size)
    r = state_radius(size)

    def paint(c, x, y):
        state_glyph(c, kind, x + r + 0.5, y + h / 2, r)
        c.text(x + 2 * r + 8, y + base, s, size, bold, color, role='label', owner='status')
    return Box(2 * r + 8 + fonts.width(s, size, bold), h, base, paint)


def level(n, room, exact, c, quiet=False):
    """A three-step marker and its word: hollow, grey, solid. Only the top step is bold, and
    not even that one where the level is `quiet`: at the end of a row whose title leads."""
    s, step, size = str(n['level']), n['step'], c.p.size(n.get('size'))
    h, base = line_metrics(size)
    k, bold = c.k, step == 3 and not quiet

    def paint(c, x, y):
        c.rect(x, y + h / 2 - 4 * k, 8 * k, 8 * k, (PAPER, RULE, LINE)[step - 1], LINE)
        c.text(x + 14 * k, y + base, s, size, bold, INK, role='label', owner='level')
    return Box(14 * k + fonts.width(s, size, bold), h, base, paint)


def icon(n, room, exact, c):
    color, k = TONES[n.get('tone', 'ink')], c.k

    def paint(c, x, y):
        ICONS[n['icon']](c, x + 8 * k, y + 8 * k, color, k)
        if n.get('badge') is not None:
            badge(c, x + 14 * k, y + 2 * k, n['badge'])
    return Box(16 * k, 16 * k, _mid(16 * k, c.p.body), paint)


# ---- composites --------------------------------------------------------------
def cell(v, room, c, disabled=False):
    """One table or kv value: a string, a rich text {t, b, …} or any leaf component."""
    if v is None or v == '':
        return Box(0, 0, 0, lambda c, x, y: None)
    if isinstance(v, dict) and 't' not in v:
        return LEAVES[next(iter(v))].build(v, room, False, c)
    v = v if isinstance(v, dict) else {'t': v}
    top, sub, size, small = str(v['t']), v.get('b'), c.p.body, c.p.small
    bold, mono = v.get('bold', False), v.get('mono', False)
    color = DIS if disabled else TONES[v.get('tone', 'ink')]
    if v.get('trunc') and room is not None:
        top = fonts.clip(top, room, size, bold, mono)
    w = fonts.width(top, size, bold, mono)
    if sub is None:
        h, base = line_metrics(size)
        return Box(w, h, base, lambda c, x, y: c.text(x, y + base, top, size, bold, color, mono=mono,
                                                      room=room, owner='cell'))
    sub = str(sub)

    def paint(c, x, y):
        c.text(x, y + size, top, size, bold, color, mono=mono, room=room, owner='cell')
        c.text(x, y + size + small + 5, sub, small, False, DIS if disabled else MUTE, room=room, owner='cell')
    return Box(max(w, fonts.width(sub, small)), size + small + 9, size, paint)


def _columns(cols, rows, room, c):
    """Column widths: a number is fixed, "fill" shares what is left, otherwise the column hugs its content."""
    cols = [col if isinstance(col, dict) else {'head': col} for col in cols]
    widths = []
    for j, col in enumerate(cols):
        if isinstance(col.get('w'), (int, float)):
            widths.append(col['w'])
        elif col.get('w') == 'fill':
            widths.append(None)
        else:
            content = [cell(row[j], None, c).w for row in rows if j < len(row)]
            widths.append(max([fonts.width(*caps(col.get('head', ''), c.p), True)] + content) + 2 * CELL_PAD)
    fixed = sum(w for w in widths if w is not None)
    fills = widths.count(None)
    if fills:
        share = (room - fixed) / fills
        if share < 4 * CELL_PAD:
            c.problem('zone_overflow', 'table', f'fixed columns take {fixed:.0f}px of {room:.0f}px, '
                      f'leaving {max(share, 0):.0f}px per fill column', 'narrow a column or drop one')
        widths = [max(share, 4 * CELL_PAD) if w is None else w for w in widths]
    elif fixed > room + 0.5:
        c.problem('zone_overflow', 'table', f'columns need {fixed:.0f}px, room {room:.0f}px',
                  'narrow a column, drop one, or set "trunc" on a long cell in a fixed column')
    return cols, widths


def _select(c, x, y, w, h):
    """Mark a row as selected: the fill, and a bar that survives a washed-out display and print."""
    c.rect(x, y, w, h, SEL, None)
    c.rect(x, y, 3, h, LINE, None)


def table(n, room, exact, c):
    rows, head_h = n.get('rows', []), c.p.head
    cols, widths = _columns(n['table'], rows, room, c)
    two = any(isinstance(v, dict) and 'b' in v for row in rows for v in row)
    row_h = n.get('row', c.p.row_two if two else c.p.row)
    total, foot = sum(widths), n.get('foot')
    selected, greyed = set(n.get('selected', [])), set(n.get('disabled', []))
    lefts = [sum(widths[:j]) for j in range(len(widths))]

    def paint(c, x, y):
        c.line(x, y, x + total, y, LINE, 1.2)
        for col, left, w in zip(cols, lefts, widths):
            head, size = caps(col.get('head', ''), c.p)
            end = col.get('align') == 'end'
            c.text(x + left + (w - CELL_PAD if end else CELL_PAD), y + head_h / 2 + 4, head, size, True, MID,
                   'end' if end else 'start', room=w - 2 * CELL_PAD + 4, role='label', owner='table head')
        c.line(x, y + head_h, x + total, y + head_h, LINE)
        top = y + head_h
        for r, row in enumerate(rows):
            if r in selected:
                _select(c, x, top, total, row_h)
            with c.on_fill(r in selected):
                for v, col, left, w in zip(row, cols, lefts, widths):
                    box = cell(v, w - 2 * CELL_PAD, c, r in greyed)
                    dx = w - CELL_PAD - box.w if col.get('align') == 'end' else CELL_PAD
                    box.paint(c, x + left + dx, top + (row_h - box.h) / 2)
            top += row_h
            c.line(x, top, x + total, top, HAIR)
        if foot:
            c.text(x + CELL_PAD, top + c.p.small + 7, str(foot), c.p.small, False, MUTE, role='label', owner='table foot')
        for e in n.get('elements', []):
            c.element(e['ref'], _table_part(e, x, y, lefts, widths, head_h, row_h, len(rows)), e.get('links', ()))
    return Box(total, head_h + row_h * len(rows) + (c.p.small + 15 if foot else 0), head_h / 2 + 4, paint)


def _table_part(e, x, y, lefts, widths, head_h, row_h, count):
    """The box an entry of a table's "elements" names: a row, a column or one cell."""
    if 'cell' in e:
        r, j = e['cell']
        return (x + lefts[j], y + head_h + row_h * r, widths[j], row_h)
    if 'row' in e:
        return (x, y + head_h + row_h * e['row'], sum(widths), row_h)
    j = e['col']
    return (x + lefts[j], y, widths[j], head_h + row_h * count)


def kv(n, room, exact, c):
    """A definition list: muted keys in one column, values in the next."""
    pairs, touch = n['kv'], c.p.touches
    small = c.p.sub if touch else c.p.small       # beside a 17-unit value a 13-unit key reads as a caption, not as its name
    lh = n.get('line', c.p.control - 6)
    key_w = n.get('key_w') or max([72] + [fonts.width(str(k), small) + 20 for k, _ in pairs])
    boxes = [cell(v, room - key_w if exact else None, c) for _, v in pairs]
    w = room if exact else key_w + max([b.w for b in boxes] + [0])

    def paint(c, x, y):
        for i, ((k, _), box) in enumerate(zip(pairs, boxes)):
            mid = y + i * lh + lh / 2
            # on a touch canvas a key stands on the baseline of its value; centred by its capitals it would ride above it
            base = mid - box.h / 2 + box.base if touch and box.h else mid + small * CAP_MID
            c.text(x, base, str(k), small, False, MUTE, room=key_w - 6, role='label', owner='kv key')
            box.paint(c, x + key_w, mid - box.h / 2)
    return Box(w, lh * len(pairs), lh / 2 + small * CAP_MID, paint)


def code(n, room, exact, c):
    """A numbered record reader: mono lines, highlighted lines, small tags at the right."""
    lines, first, lit = [str(s) for s in n['code']], n.get('first', 1), set(n.get('highlight', []))
    marks = {int(k): str(v) for k, v in n.get('marks', {}).items()}
    size, gutter = c.p.small, 40
    lh = size + 6
    h = len(lines) * lh + 10

    def paint(c, x, y):
        c.rect(x, y, room, h, PAPER, RULE)
        c.line(x + gutter, y, x + gutter, y + h, HAIR)
        for i, run in enumerate(lines):
            no, top = first + i, y + 5 + i * lh
            base = top + _mid(lh, size)
            if no in lit:
                _select(c, x + 1, top, room - 2, lh)
            with c.on_fill(no in lit):
                c.text(x + gutter - 7, base, no, c.p.caps, False, MUTE, 'end', True, role=None)
            tag, tag_size = caps(marks[no], c.p) if no in marks else (None, 0)
            tag_w = fonts.width(tag, tag_size, True) + 12 if tag else 0
            c.text(x + gutter + 9, base, run, size, no in lit, INK, mono=True,
                   room=room - gutter - 18 - (tag_w + 8 if tag else 0), owner='code line')
            if tag:
                c.rect(x + room - tag_w - 8, top + 2, tag_w, lh - 4, PAPER, LINE)
                c.text(x + room - 8 - tag_w / 2, base, tag, tag_size, True, INK, 'middle', role='label')
    return Box(room, h, 5 + _mid(lh, size), paint)


def tree(n, room, exact, c):
    """An outline of [depth, kind, label] rows; kind is open, closed or leaf."""
    nodes, selected, icons = n['tree'], n.get('selected'), n.get('icons', False)
    lh, size = c.p.control - 4, c.p.body
    k = c.k
    text_x = (30 if icons else 14) * k

    def paint(c, x, y):
        for i, (depth, kind, name) in enumerate(nodes):
            top, left = y + i * lh, x + 6 * k + depth * 14 * k
            on = name == selected
            if on:
                _select(c, x, top, room, lh)
            if kind != 'leaf':
                chevron(c, left + 3 * k, top + lh / 2, 'down' if kind == 'open' else 'right', 2.6 * k, MID)
            if icons:
                ICONS['file' if kind == 'leaf' else 'folder'](c, left + 17 * k, top + lh / 2, MID, k)
            c.text(left + text_x, top + _mid(lh, size), str(name), size, on, room=room - (left + text_x - x) - 6,
                   owner='tree row')
    return Box(room, lh * len(nodes), _mid(lh, size), paint)


# ---- touch canvases: bars, lists, placeholders ----------------------------------
def _performs(c, part, box, name):
    """An interactive part of a component: its hit box, and its element when it has a ref."""
    x, y, w, h = box
    if part.get('ref'):
        c.element(part['ref'], box, part.get('links', ()))
    if not part.get('disabled'):
        c.hit(x, y, w, h, name)


def navbar(n, room, exact, c):
    """The bar at the top of a screen: the way back, the title, up to two actions. The back
    control is not written in the spec: it is drawn when the screen has a parent, the way
    the canvas's platform draws it. A large bar puts the title on a row of its own."""
    p, k = c.p, c.k
    title, large, actions = str(n['navbar']), n.get('large', False), n.get('actions', [])
    back, given = c.app.get('back'), n.get('back') or {}
    bar, side, slot = p.bar['height'], p.margin[1], max(p.touch, 2 * 16 * k - 4)
    row = p.bar.get('row', bar)         # the part of the bar that holds its controls; the rest is room under them
    h = bar + (p.bar['large'] if large else 0)
    centred = p.platform == 'ios'
    size = p.title if row >= 56 else p.strong         # a taller row holds a larger title
    title_w = fonts.width(title, size, True)

    def paint(c, x, y):
        mid, left, right = y + row / 2, x + side, x + room - side
        if back is not None:
            if centred:         # a chevron and the title of the screen it returns to
                chevron(c, left + 2.5 * k, mid, 'left', 5 * k, INK)
                left += 5 * k + 6
                spare = (x + (room - title_w) / 2 if not large else right) - left - 12
                if back and fonts.width(back, p.body) <= spare:
                    left += c.text(left, mid + p.body * CAP_MID, back, p.body, role='label', owner='navbar back')
            else:
                ICONS['back'](c, left + 5.5 * k, mid, INK, k)
                left += 16 * k
            _performs(c, given, (x, y, max(left - x + 8, slot), row), 'back')
            c.back = True
            left += 16
        for action in reversed(actions):
            ink = DIS if action.get('disabled') else INK
            if 'icon' in action:
                ICONS[action['icon']](c, right - 8 * k, mid, ink, k)
                if action.get('badge') is not None:
                    badge(c, right - 2 * k, mid - 8 * k, action['badge'])
                box = (right - 8 * k - slot / 2, y, slot, row)
                right -= slot
            else:
                w = c.text(right, mid + p.body * CAP_MID, action['t'], p.body, True, ink, 'end', role='label', owner='navbar action')
                box = (right - w - 8, y, w + 16, row)
                right -= w + 16
            _performs(c, action, box, action.get('t') or action['icon'])
        if large:
            big = p.bar['large_title']
            c.text(x + side, y + bar + p.bar['large'] / 2 + big * CAP_MID - 3, title, big, True, INK,
                   room=room - 2 * side, role='line', owner='navbar title')
        elif centred:
            c.text(x + room / 2, mid + size * CAP_MID, title, size, True, INK, 'middle',
                   room=room - 2 * max(left - x, x + room - right) - 8, role='line', owner='navbar title')
        else:
            c.text(left, mid + size * CAP_MID, title, size, True, INK, room=right - left - 8, role='line', owner='navbar title')
    return Box(room, h, _mid(row, size), paint)


def tabbar(n, room, exact, c):
    """The bar of top-level destinations. Its items, their order and the selected one come
    from the project's tabs and the screen's own tab; the node carries only the badges."""
    p, k = c.p, c.k
    tabs, current, badges = c.app.get('tabs', []), c.app.get('tab'), n['tabbar']
    h, size = p.tabbar, p.caps
    pill = p.platform == 'android'          # a fill behind the selected glyph
    glyph_h = 32 if pill else 16 * k
    top = (h - glyph_h - 4 - round(size * 1.3)) / 2
    if not tabs:
        c.problem('spec', 'tabbar', 'the project declares no tabs', 'list them under "app": {"tabs": […]} in project.json')

    def paint(c, x, y):
        cell = room / max(len(tabs), 1)
        for i, tab in enumerate(tabs):
            on, cx, cy = tab['key'] == current, x + cell * (i + 0.5), y + top + glyph_h / 2
            ink = INK if on else MID
            if pill and on:
                c.rect(cx - 32, y + top, 64, glyph_h, SEL, None)
            ICONS[tab['icon']](c, cx, cy, ink, k)
            if badges.get(tab['key']) not in (None, 0, '0'):      # a count of nothing draws no badge
                badge(c, cx + 9 * k, cy - 7 * k, badges[tab['key']])
            c.text(cx, y + top + glyph_h + 4 + size, tab['label'], size, on, ink, 'middle', room=cell - 4,
                   role='label', owner='tab')
            _performs(c, dict(tab, links=c.app.get('tab_links', {}).get(tab['key'], ())), (x + cell * i, y, cell, h), tab['label'])
    return Box(room, h, None, paint)


def _row_text(c, row, x, top, h, room, ink):
    """The title of a list row and the line under it, centred as one block."""
    title, sub = str(row['t']), row.get('b')
    body, small = c.p.body, c.p.sub
    if row.get('trunc'):
        title = fonts.clip(title, room, body)
    if sub is None:
        c.text(x, top + _mid(h, body), title, body, False, ink, room=room, owner='list row')
        return
    block = top + (h - body - 4 - small) / 2
    c.text(x, block + body * ASCENT, title, body, False, ink, room=room, owner='list row')
    c.text(x, block + body + 4 + small * ASCENT, str(sub), small, False, DIS if ink == DIS else MUTE, room=room, owner='list row')


def _tile(c, lead, x, y, off):
    """The square at the head of a list row: a caps word over the figure a reader decides by.
    It gives a list an edge to read down and puts that figure first."""
    word, size = caps(lead.get('caps', ''), c.p)
    c.rect(x, y, TILE, TILE, PAPER, DIS if off else LINE, 1.2)
    if word:
        c.text(x + TILE / 2, y + 6 + size, word, size, True, DIS if off else MID, 'middle', room=TILE - 6, role='label', owner='row tile')
    c.text(x + TILE / 2, y + TILE - 9, str(lead['tile']), c.p.title, True, DIS if off else INK, 'middle', room=TILE - 6,
           role='data', owner='row tile')


def list_(n, room, exact, c):
    """Rows of one kind: a title, an optional line under it, a leading glyph and a trailing
    value or control. A list that spans its band draws its rows edge to edge. `swiped`
    shows one row pulled aside with the actions that lie behind it."""
    p, k = c.p, c.k
    rows, selected, swiped = n['list'], set(n.get('selected', [])), n.get('swiped') or {}
    heights = [p.row_two if row.get('b') is not None else p.row for row in rows]
    chevrons = p.platform != 'android'      # a row that opens something says so with a chevron, where the platform does
    # on a touch canvas a state at the end of a row is as quiet as a value there: the title is the one line at body size
    quiet = {'status': {'size': 'sub', 'tone': 'mid'}, 'level': {'size': 'sub'}} if p.touches else {}

    def trailing(node):
        kind = next(iter(node))
        if kind == 'level' and p.touches:       # the marker says how high; a bold word there would stand over the row's title
            return level({**quiet[kind], **node}, None, False, c, quiet=True)
        return LEAVES[kind].build({**quiet.get(kind, {}), **node}, None, False, c)
    trails = [None if row.get('trail') is None or not isinstance(row['trail'], dict) else trailing(row['trail']) for row in rows]
    behind = [(a, max(fonts.width(str(a['t']), p.sub, True) + 28, 72)) for a in swiped.get('actions', [])]

    def content(c, row, trail, x, top, h, width):
        ink = DIS if row.get('disabled') else INK
        left, right = x, x + width
        lead = row.get('lead')
        if isinstance(lead, dict):
            _tile(c, lead, x, top + (h - TILE) / 2, ink == DIS or lead.get('disabled'))
            left += TILE + 12
        elif lead == 'thumb':
            c.rect(x, top + (h - 40) / 2, 40, 40, SOFT, HAIR)
            left += 52
        elif lead:
            ICONS[lead](c, x + 8 * k, top + h / 2, MID if ink == INK else DIS, k)
            left += 16 * k + 12
        if row.get('chevron') and chevrons:
            chevron(c, right - 2 * k, top + h / 2, 'right', (4 if p.touches else 3.5) * k, MUTE)
            right -= 4 * k + 10
        if trail is not None:
            trail.paint(c, right - trail.w, top + (h - trail.h) / 2)
            right -= trail.w + 12
        elif row.get('trail') is not None:
            right -= c.text(right, top + _mid(h, p.sub), str(row['trail']), p.sub, False, DIS if ink == DIS else MUTE, 'end',
                            owner='list row') + 12
        _row_text(c, row, left, top, h, right - left, ink)
        return left

    def paint(c, x, y):
        inner_x, inner_w, outer_x, outer_w = c.span or (x, room, x, room)
        x0, x1 = (outer_x, outer_x + outer_w) if abs(x - inner_x) < 0.5 and abs(room - inner_w) < 0.5 else (x, x + room)
        top = y
        for i, (row, trail, h) in enumerate(zip(rows, trails, heights)):
            if i in selected:
                _select(c, x0, top, x1 - x0, h)
            pulled = sum(w for _, w in behind) if i == swiped.get('row') else 0
            with c.on_fill(i in selected), c.window(x0, top, x1 - x0 - pulled, h):
                left = content(c, row, trail, x - pulled, top, h, room)
                if row.get('ref') or row.get('links') or row.get('chevron'):
                    _performs(c, row, (x0, top, x1 - x0, h), row['t'])
            at = x1 - pulled
            for j, (action, w) in enumerate(behind if pulled else ()):
                last = j == len(behind) - 1         # the action a full swipe would take is the solid one
                c.rect(at, top, w, h, LINE if last else SEL, None)
                c.text(at + w / 2, top + _mid(h, p.sub), str(action['t']), p.sub, True, PAPER if last else INK, 'middle',
                       role='label', owner='row action')
                _performs(c, action, (at, top, w, h), action['t'])
                c.dismisses += bool(action.get('dismiss'))
                if not action.get('links') and not action.get('dismiss'):
                    c.problem('untargeted_choice', f'row action {_q(action["t"])}', 'it performs no link and is not marked as dismissing')
                at += w
            top += h
            c.line(left + pulled if i < len(rows) - 1 else x0, top, x1, top, HAIR)
    return Box(room, sum(heights), _mid(heights[0], p.body) if rows else None, paint)


def skeleton(n, room, exact, c):
    """Bars where content will be while it loads, in the shape of the rows to come: `lead`
    is what stands at the head of those rows. It never carries text."""
    kind, count, p = n['skeleton'], n.get('count', 3), c.p
    step = p.row_two if kind == 'list' else round(p.body * 1.5)
    head = {'tile': TILE, 'thumb': 40, 'glyph': 16 * c.k}.get(n.get('lead'), 0)

    def paint(c, x, y):
        inner_x, inner_w, outer_x, outer_w = c.span or (x, room, x, room)
        edge = outer_x + outer_w if abs(x - inner_x) < 0.5 and abs(room - inner_w) < 0.5 else x + room      # dividers end where those of a list do
        left = x + (head + 12 if head else 0)
        for i in range(count):
            top = y + i * step
            if kind == 'list':
                if head:
                    c.rect(x, top + (step - head) / 2, head, head, SOFT, None)
                c.rect(left, top + step / 2 - 15, (x + room - left) * 0.55, 12, SEL, None)
                c.rect(left, top + step / 2 + 5, (x + room - left) * 0.4, 9, SOFT, None)
                c.rect(x + room - 40, top + step / 2 - 4.5, 40, 9, SOFT, None)
                c.line(left, top + step, edge, top + step, HAIR)
            else:
                c.rect(x, top + step / 2 - 5, room * (0.6 if i == count - 1 else 1 - 0.06 * (i % 2)), 10, SOFT, None)
    return Box(room, step * count, None, paint)


def pull(n, room, exact, c):
    """The row that shows above a list while it is pulled down to refresh: the progress
    glyph and its word, centred."""
    s, size, h = str(n['pull']), c.p.sub, c.p.control
    r = state_radius(size)
    w = 2 * r + 8 + fonts.width(s, size)

    def paint(c, x, y):
        left = x + (room - w) / 2
        state_glyph(c, 'progress', left + r + 0.5, y + h / 2, r)
        c.text(left + 2 * r + 8, y + _mid(h, size), s, size, False, MUTE, role='label', owner='pull')
    return Box(room, h, _mid(h, size), paint)


def toast(item, c, x, y, w):
    """A short message over the page that goes away by itself: an ink bar with paper text
    and at most one action. What it covers can no longer be read or touched."""
    p = c.p
    h, size, action = max(p.control, p.touch), p.sub, item.get('action')
    c.cover(x, y - h, w, h, INK)
    right = x + w - 16
    if action:
        aw = c.text(right, y - h + _mid(h, size), action['t'], size, True, PAPER, 'end', role='label', owner='toast action')
        c.line(right - aw, y - h + _mid(h, size) + 2.5, right, y - h + _mid(h, size) + 2.5, PAPER, 1)
        _performs(c, action, (right - aw - 12, y - h, aw + 28, h), action['t'])
        right -= aw + 24
    c.text(x + 16, y - h + _mid(h, size), str(item['toast']), size, False, PAPER, room=right - x - 16, role='line', owner='toast')


# ---- a plan of places, and the box where a picture will be -----------------------
def _wall(c, spec, x0, x1, y, out):
    """One level wall of a plan. A word makes it a window: a double line that carries the
    word. {"door": …} leaves a gap in it, with the word outside the room."""
    word, size = caps(spec if isinstance(spec, str) else (spec or {}).get('door', ''), c.p)
    if isinstance(spec, dict):
        at = {'start': x0 + 20, 'middle': (x0 + x1 - DOOR) / 2}.get(spec.get('at', 'end'), x1 - 20 - DOOR)
        c.line(x0, y, at, y, LINE, 1.2)
        c.line(at + DOOR, y, x1, y, LINE, 1.2)
        if word:
            c.text(at + DOOR / 2, y + out * (6 + size / 2) + size * CAP_MID, word, size, True, MID, 'middle', role='label', owner='plan wall')
        return
    c.line(x0, y, x1, y, LINE, 1.2)
    if word:
        tw = fonts.width(word, size, True)
        c.line(x0, y - out * 3, x1, y - out * 3, LINE)
        c.rect((x0 + x1 - tw) / 2 - 8, y - 8, tw + 16, 16, PAPER, None)
        c.text((x0 + x1) / 2, y - out * 1.5 + size * CAP_MID, word, size, True, MID, 'middle', role='label', owner='plan wall')


DOOR, PLAN_GAP, AISLE, BLOCK = 56, 6, 12, 20


def plan(n, room, exact, c):
    """A floor plan to pick a place from: rows of seats, blocks for the furniture between
    them, a gap for an aisle, and the walls of the room with what is in them. A reader
    chooses a seat by where it is, and a grid of numbers alone would not show that."""
    p, rows, walls, legend = c.p, n['plan'], n.get('walls') or {}, n.get('legend') or {}
    gap, tall, size = p.row_gap, p.control, p.sub
    pad = gap if walls else 0
    columns = max([sum(cell.get('span', 1) if isinstance(cell, dict) else 1 for cell in row) for row in rows if row] + [1])
    wide = (room - 2 * pad - gap * (columns - 1)) / columns if exact else round(tall * 4 / 3)
    heights = [AISLE if not row else tall if any(isinstance(cell, dict) and 'seat' in cell for cell in row) else BLOCK for row in rows]
    body = sum(heights) + PLAN_GAP * (len(rows) - 1)
    out_w = columns * wide + gap * (columns - 1) + 2 * pad
    label = caps('x', p)[1]

    def outside(spec):      # the room a wall's word takes outside the outline
        return 0 if not spec else label + 9 if isinstance(spec, dict) and spec.get('door') else 8 if isinstance(spec, str) else 0
    head, foot = outside(walls.get('top')), outside(walls.get('bottom'))
    samples = [(key, str(legend[key])) for key in ('free', 'taken', 'picked', 'mark') if legend.get(key)]
    legend_w = sum(22 + fonts.width(word, p.small) for _, word in samples) + 14 * max(len(samples) - 1, 0)
    w = max(out_w, legend_w)
    h = head + 2 * pad + body + foot + (12 + 16 if samples else 0)

    def seat(c, cell, x, y, sw, sh):
        name, taken, picked = str(cell['seat']), cell.get('taken', False), cell.get('picked', False)
        fill, edge, ink = (LINE, LINE, PAPER) if picked else (SEL, None, DIS) if taken else (PAPER, LINE, INK)
        c.rect(x, y, sw, sh, fill, edge)
        c.text(x + sw / 2, y + _mid(sh, size), name, size, picked, ink, 'middle', room=sw - 6, role='data', owner='seat')
        if cell.get('mark'):
            c.rect(x + sw - 11, y + 5, 6, 6, ink, None)
        c.control(x, y, sw, sh, name)
        if not taken:
            c.hit(x, y, sw, sh, name)

    def paint(c, x, y):
        ox, oy = x + (w - out_w) / 2, y + head
        if walls:
            for side in (ox, ox + out_w):
                c.line(side, oy, side, oy + 2 * pad + body, LINE, 1.2)
            _wall(c, walls.get('top'), ox, ox + out_w, oy, -1)
            _wall(c, walls.get('bottom'), ox, ox + out_w, oy + 2 * pad + body, 1)
        top = oy + pad
        for row, row_h in zip(rows, heights):
            at = ox + pad
            for cell in row or ():
                span = cell.get('span', 1) if isinstance(cell, dict) else 1
                cell_w = span * wide + (span - 1) * gap
                if isinstance(cell, dict) and 'seat' in cell:
                    seat(c, cell, at, top, cell_w, row_h)
                elif isinstance(cell, dict):
                    c.rect(at, top, cell_w, row_h, SOFT, HAIR)
                    word, caps_size = caps(cell['block'], p)
                    if word.strip():
                        c.text(at + cell_w / 2, top + row_h / 2 + caps_size * CAP_MID, word, caps_size, True, MID, 'middle',
                               room=cell_w - 6, role='label', owner='plan block')
                at += cell_w + gap
            top += row_h + PLAN_GAP
        at, base = x + (w - legend_w) / 2, y + h - 16
        for key, word in samples:       # one sample of each state the plan uses, drawn as the plan draws it
            if key == 'mark':
                c.rect(at + 5, base + 5, 6, 6, INK, None)
            else:
                c.rect(at, base, 16, 16, {'free': PAPER, 'taken': SEL, 'picked': LINE}[key], None if key == 'taken' else LINE)
            at += 22 + c.text(at + 22, base + 8 + p.small * CAP_MID, word, p.small, False, MUTE, role='label', owner='plan legend') + 14
    return Box(w, h, None, paint)


def media(n, room, exact, c):
    """A crossed box where a picture, a map or a code will be, with a word for what goes
    there. The crossing is the usual sign for "an image here", and nothing is drawn inside
    that could be reviewed as the image."""
    word, size = caps(n['media'], c.p)
    h = n.get('h') or (room if exact else 96) / n.get('ratio', 1)
    w = room if exact else h * n.get('ratio', 1)

    def paint(c, x, y):
        c.rect(x, y, w, h, None, HAIR)
        c.line(x, y, x + w, y + h, HAIR)
        c.line(x, y + h, x + w, y, HAIR)
        if word.strip():
            tw = fonts.width(word, size, True)
            c.rect(x + (w - tw) / 2 - 6, y + h / 2 - size, tw + 12, 2 * size, PAPER, None)
            c.text(x + w / 2, y + h / 2 + size * CAP_MID, word, size, True, MID, 'middle', room=w - 8, role='label', owner='media')
    return Box(w, h, None, paint)


# ---- illustrations -----------------------------------------------------------
def device(n, room, exact, c):
    """A phone outline with bars where content would be. It never carries text."""
    variant, w, h = n['device'], room if exact else 150, n.get('h', 300)

    def paint(c, x, y):
        c.rect(x, y, w, h, PAPER, LINE, 1.2)
        c.line(x + w * 0.38, y + 9, x + w * 0.62, y + 9, RULE, 2)
        c.line(x, y + 20, x + w, y + 20, HAIR)
        c.line(x + 12, y + 35, x + w * 0.5, y + 35, MID, 2)
        c.line(x, y + 50, x + w, y + 50, HAIR)
        left, inner = x + 12, w - 24
        if variant == 'profile':
            c.circle(left + 15, y + 80, 15, SOFT, RULE)
            c.line(left + 42, y + 74, left + inner * 0.8, y + 74, MID, 2)
            c.line(left + 42, y + 86, left + inner * 0.6, y + 86, HAIR, 2)
            for i in range((h - 190) // 34):
                top = y + 122 + i * 34
                c.line(left, top, left + inner * 0.35, top, RULE, 2)
                c.line(left, top + 11, left + inner * (0.9 - i * 0.1), top + 11, HAIR, 2)
                c.line(left, top + 21, left + inner, top + 21, HAIR)
        elif variant == 'form':
            c.line(left, y + 74, left + inner * 0.5, y + 74, MID, 2)
            for i in range(2):
                c.rect(left, y + 92 + i * 38, inner, 26, PAPER, RULE)
            c.rect(left, y + h - 58, inner, 26, SEL, RULE)
        elif variant == 'pass':
            side = min(inner - 16, h - 150)
            qx, qy = x + (w - side) / 2, y + 70
            c.rect(qx, qy, side, side, PAPER, LINE)
            step = side / 6
            for i, j in ((0, 0), (4, 0), (0, 4), (2, 2), (3, 1), (1, 3), (4, 3), (3, 4), (5, 5), (2, 0), (5, 2)):
                c.rect(qx + step * i + 2, qy + step * j + 2, step - 4, step - 4, LINE if (i + j) % 2 == 0 else MUTE, None)
            c.line(left + inner * 0.2, qy + side + 18, left + inner * 0.8, qy + side + 18, MID, 2)
            c.line(left + inner * 0.3, qy + side + 30, left + inner * 0.7, qy + side + 30, HAIR, 2)
        else:
            for i in range((h - 90) // 36):
                top = y + 74 + i * 36
                c.rect(left, top - 10, 20, 20, SOFT, HAIR)
                c.line(left + 30, top - 4, left + inner * 0.75, top - 4, RULE, 2)
                c.line(left + 30, top + 6, left + inner * (0.95 - i * 0.08), top + 6, HAIR, 2)
        c.line(x + w * 0.35, y + h - 10, x + w * 0.65, y + h - 10, RULE, 2)
    return Box(w, h, _mid(h, c.p.body), paint)


def thumb(n, room, exact, c):
    """A small screen node for maps of screens. Dashed means the screen is not there yet."""
    variant, w, h = n['thumb'], room if exact else 64, n.get('h', 44)

    def paint(c, x, y):
        dashed = variant == 'dashed'
        c.rect(x, y, w, h, SEL if variant == 'selected' else PAPER, LINE, 2 if variant == 'selected' else 1, dashed)
        c.line(x + 6, y + 9, x + w - 6, y + 9, HAIR if dashed else RULE, 2)
        for i in range(int((h - 20) // 10)):
            c.line(x + 6, y + 20 + i * 10, x + w - 6 - i * 8, y + 20 + i * 10, HAIR, 2)
    return Box(w, h, _mid(h, c.p.body), paint)


def draw(n, room, exact, c):
    """Free primitives in a box of declared size, for illustrations no component covers."""
    def colour(p, key, default):
        return GREY[p[key]] if p.get(key) else default

    def paint(c, x, y):
        for p in n['draw']:
            sw, dash = p.get('sw', 1), p.get('dash', False)
            if 'rect' in p:
                rx, ry, rw, rh = p['rect']
                c.rect(x + rx, y + ry, rw, rh, colour(p, 'fill', None), colour(p, 'stroke', LINE), sw, dash)
            elif 'line' in p:
                x1, y1, x2, y2 = p['line']
                c.line(x + x1, y + y1, x + x2, y + y2, colour(p, 'stroke', RULE), sw, dash)
            elif 'circle' in p:
                cx, cy, r = p['circle']
                c.circle(x + cx, y + cy, r, colour(p, 'fill', None), colour(p, 'stroke', LINE), sw)
            elif 'path' in p:
                c.poly([(x + px, y + py) for px, py in p['path']], colour(p, 'fill', None),
                       colour(p, 'stroke', LINE), sw, p.get('closed', False))
            else:
                tx, ty = p['xy']
                c.text(x + tx, y + ty, p['text'], p.get('size', c.p.body), p.get('bold', False),
                       colour(p, 'tone', INK), p.get('anchor', 'start'), role='label', owner='draw text')
    return Box(room, n['h'], _mid(n['h'], c.p.body), paint)


# ---- vocabulary --------------------------------------------------------------
# A property kind is a name checked by wf_nodes ('text', 'bool', 'num', 'size', …), a tuple
# of allowed values, or a function (value, scale) that returns a complaint or None.
def _numbers(value, count):
    return (isinstance(value, list) and len(value) == count
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value))


def check_draw(prims, scale):
    if not isinstance(prims, list):
        return 'expected a list of primitives'
    shapes = {'rect': 4, 'line': 4, 'circle': 3}
    for i, p in enumerate(prims):
        if not isinstance(p, dict):
            return f'primitive {i}: expected an object'
        kinds = [k for k in ('rect', 'line', 'circle', 'path', 'text') if k in p]
        if len(kinds) != 1:
            return f'primitive {i}: needs exactly one of rect, line, circle, path, text'
        kind = kinds[0]
        if kind in shapes and not _numbers(p[kind], shapes[kind]):
            return f'primitive {i}: "{kind}" takes {shapes[kind]} numbers'
        if kind == 'path' and not (isinstance(p['path'], list) and all(_numbers(pt, 2) for pt in p['path'])):
            return f'primitive {i}: "path" takes a list of [x, y] points'
        if kind == 'text' and not _numbers(p.get('xy'), 2):
            return f'primitive {i}: "text" needs "xy": [x, y]'
        if p.get('sw', 1) not in STROKES:
            return f'primitive {i}: "sw" {p["sw"]} is not a stroke weight; use one of {list(STROKES)}'
        for key in ('fill', 'stroke', 'tone'):
            if p.get(key) is not None and p[key] not in GREY:
                return f'primitive {i}: "{key}" {p[key]!r} is not a grey; use one of {sorted(GREY)}'
        if kind == 'text' and p.get('size', scale[0]) not in scale:
            return f'primitive {i}: "size" {p["size"]} is not on the scale {list(scale)}'
    return None


def check_tree(nodes, scale):
    ok = isinstance(nodes, list) and all(
        isinstance(r, list) and len(r) == 3 and isinstance(r[0], int) and r[1] in ('open', 'closed', 'leaf')
        for r in nodes)
    return None if ok else 'expected rows of [depth, "open" | "closed" | "leaf", label]'


def check_pairs(pairs, scale):
    ok = isinstance(pairs, list) and all(isinstance(p, list) and len(p) == 2 for p in pairs)
    return None if ok else 'expected a list of [key, value] pairs'


def check_selected(value, scale):
    ok = isinstance(value, (str, int)) and not isinstance(value, bool)
    return None if ok else 'expected a tab label or its position counted from 0'


def _is_text(value):
    return isinstance(value, (str, int, float)) and not isinstance(value, bool)


def _part(value, allowed, what):
    """Check an object that is a part of a component: a navbar action, a list row, a row action."""
    if not isinstance(value, dict):
        return f'{what}: expected an object'
    for key in value:
        if key not in allowed:
            return f'{what}: unknown property "{key}"; it takes {", ".join(sorted(allowed))}'
    if 't' in value and not _is_text(value['t']):
        return f'{what}: "t" is not text'
    if 'icon' in value and value['icon'] not in ICONS:
        return f'{what}: icon {value["icon"]!r} is not a glyph; use one of {", ".join(sorted(ICONS))}'
    if 'links' in value and ('ref' not in value or not isinstance(value['links'], list)):
        return f'{what}: "links" needs a list of labels and a "ref" beside it'
    if 'badge' in value and check_badge(value['badge'], ()):
        return f'{what}: "badge" {check_badge(value["badge"], ())}'
    return None


def check_badge(value, scale):
    ok = value is True or (isinstance(value, (int, str)) and not isinstance(value, bool) and str(value).strip())
    return None if ok else 'expected a count, or true for a plain dot'


def check_back(value, scale):
    return _part(value, {'ref', 'links'}, 'back')


def check_actions(value, scale):
    if not isinstance(value, list) or len(value) > 2:
        return 'expected a list of at most two actions; move the rest behind a "more" action'
    for i, action in enumerate(value):
        why = _part(action, {'t', 'icon', 'ref', 'links', 'badge', 'disabled'}, f'action {i + 1}')
        if why or ('t' in action) == ('icon' in action):
            return why or f'action {i + 1}: needs "icon" or "t", one of them'
    return None


def check_badges(value, scale):
    if not isinstance(value, dict):
        return 'expected an object of tab key to badge; write {} for no badge'
    return next((f'tab {key!r}: {check_badge(badge_, ())}' for key, badge_ in value.items() if check_badge(badge_, ())), None)


ROW = {'t', 'b', 'lead', 'trail', 'chevron', 'trunc', 'ref', 'links', 'disabled'}


def check_rows(value, scale):
    if not isinstance(value, list):
        return 'expected a list of rows'
    for i, row in enumerate(value):
        why = _part(row, ROW, f'row {i + 1}')
        if why or 't' not in row:
            return why or f'row {i + 1}: needs its title in "t"'
        lead = row.get('lead')
        if isinstance(lead, dict):
            if set(lead) - {'tile', 'caps', 'disabled'} or not _is_text(lead.get('tile')) or not _is_text(lead.get('caps', '')):
                return f'row {i + 1}: a tile is {{"tile": <figure>, "caps": <word over it>, "disabled": <true when it counts nothing>}}'
        elif lead not in (None, 'thumb') and lead not in ICONS:
            return f'row {i + 1}: lead {lead!r} is not "thumb", a glyph or a tile'
    return None


def check_plan(rows, scale):
    if not isinstance(rows, list) or not rows:
        return 'expected a list of rows: a row is a list of cells, or null for an aisle'
    for i, row in enumerate(rows):
        if row is None:
            continue
        if not isinstance(row, list) or not row:
            return f'row {i + 1}: expected a list of cells, or null for an aisle'
        for j, cell in enumerate(row):
            what = f'row {i + 1}, cell {j + 1}'
            if cell is None:
                continue
            if not isinstance(cell, dict) or ('seat' in cell) == ('block' in cell):
                return f'{what}: expected {{"seat": <name>}}, {{"block": <word>}}, or null for a gap'
            allowed = {'seat', 'taken', 'picked', 'mark'} if 'seat' in cell else {'block', 'span'}
            if set(cell) - allowed or not _is_text(cell.get('seat', cell.get('block'))):
                return f'{what}: it takes {", ".join(sorted(allowed))}, and its first value is text'
            if any(not isinstance(cell[key], bool) for key in ('taken', 'picked', 'mark') if key in cell):
                return f'{what}: "taken", "picked" and "mark" are true or false'
            if 'span' in cell and not (isinstance(cell['span'], int) and cell['span'] > 0):
                return f'{what}: "span" is a whole number of cells'
    return None


def check_walls(value, scale):
    ok = isinstance(value, dict) and set(value) <= {'top', 'bottom'} and all(
        _is_text(wall) or isinstance(wall, dict) and set(wall) <= {'door', 'at'} and _is_text(wall.get('door', ''))
        and wall.get('at', 'end') in ('start', 'middle', 'end') for wall in value.values())
    return None if ok else 'expected {"top": …, "bottom": …}: a word for a window, or {"door": <word>, "at": "start" | "middle" | "end"}'


def check_legend(value, scale):
    ok = isinstance(value, dict) and set(value) <= {'free', 'taken', 'picked', 'mark'} and all(_is_text(word) for word in value.values())
    return None if ok else 'expected the word for each state to show: {"free": …, "taken": …, "picked": …, "mark": …}'


def check_swiped(value, scale):
    if not isinstance(value, dict) or set(value) != {'row', 'actions'} or not isinstance(value['row'], int) \
            or not isinstance(value['actions'], list) or not value['actions']:
        return 'expected {"row": <position from 0>, "actions": [{"t": …, "ref": …, "links": […]}]}'
    for i, action in enumerate(value['actions']):
        why = _part(action, {'t', 'ref', 'links', 'dismiss'}, f'row action {i + 1}')
        if why or 't' not in action:
            return why or f'row action {i + 1}: needs its label in "t"'
    return None


ICON = tuple(sorted(ICONS))
LEAVES = {
    'title': Leaf(title, 'text', {}, False),
    'text': Leaf(text, 'text', {'size': 'size', 'bold': 'bool', 'tone': 'tone', 'mono': 'bool', 'trunc': 'bool',
                                'align': ('start', 'middle', 'end')}, False),
    'label': Leaf(label, 'text', {}, False),
    'para': Leaf(para, 'text', {'size': 'size', 'bold': 'bool', 'tone': 'tone', 'lines': 'num'}, True),
    'limit': Leaf(limit, 'text', {'for': 'text'}, False),
    'link': Leaf(link, 'text', {'size': 'size', 'bold': 'bool', 'disabled': 'bool', 'arrow': 'bool', 'icon': ICON}, False),
    'band': Leaf(band, 'text', {'value': 'text', 'clauses': 'texts'}, True),
    'button': Leaf(button, 'text', {'primary': 'bool', 'selected': 'bool', 'disabled': 'bool', 'small': 'bool',
                                    'icon': ICON, 'dismiss': 'bool'}, False),
    'field': Leaf(field, 'text', {'label': 'text', 'placeholder': 'text', 'hint': 'text', 'disabled': 'bool',
                                  'mono': 'bool', 'icon': ('search', 'select', 'date'), 'focus': 'bool'}, False),
    'textarea': Leaf(textarea, 'text', {'label': 'text', 'placeholder': 'text', 'rows': 'num', 'focus': 'bool'}, True),
    'checkbox': Leaf(_check('checkbox'), 'text', {'on': 'bool', 'disabled': 'bool'}, False),
    'radio': Leaf(_check('radio'), 'text', {'on': 'bool', 'disabled': 'bool'}, False),
    'toggle': Leaf(toggle, 'text', {'on': 'bool', 'disabled': 'bool'}, False),
    'tabs': Leaf(tabs, 'list', {'selected': check_selected}, True),
    'segmented': Leaf(segmented, 'texts', {'selected': 'text', 'disabled': 'texts', 'cell': 'num', 'label': 'text'}, False),
    'chip': Leaf(chip, 'text', {'removable': 'bool', 'selected': 'bool', 'menu': 'bool', 'disabled': 'bool'}, False),
    'status': Leaf(status, 'text', {'glyph': tuple(sorted(STATES)), 'bold': 'bool', 'tone': 'tone', 'size': 'size'}, False),
    'level': Leaf(level, 'text', {'step': (1, 2, 3), 'size': 'size'}, False),
    'icon': Leaf(icon, ICON, {'tone': 'tone', 'badge': check_badge}, False),
    'table': Leaf(table, 'list', {'rows': 'list', 'row': 'num', 'selected': 'ints', 'disabled': 'ints',
                                  'foot': 'text', 'elements': 'list'}, True),
    'kv': Leaf(kv, check_pairs, {'key_w': 'num', 'line': 'num'}, False),
    'code': Leaf(code, 'texts', {'first': 'num', 'highlight': 'ints', 'marks': 'map'}, True),
    'tree': Leaf(tree, check_tree, {'selected': 'text', 'icons': 'bool'}, True),
    'device': Leaf(device, ('list', 'form', 'profile', 'pass'), {'h': 'num'}, False),
    'thumb': Leaf(thumb, ('plain', 'selected', 'dashed'), {'h': 'num'}, False),
    'draw': Leaf(draw, check_draw, {'h': 'num'}, False),
    'navbar': Leaf(navbar, 'text', {'back': check_back, 'actions': check_actions, 'large': 'bool'}, True),
    'tabbar': Leaf(tabbar, check_badges, {}, True),
    'list': Leaf(list_, check_rows, {'selected': 'ints', 'swiped': check_swiped}, True),
    'skeleton': Leaf(skeleton, ('list', 'text'), {'count': 'num', 'lead': ('tile', 'thumb', 'glyph')}, True),
    'plan': Leaf(plan, check_plan, {'walls': check_walls, 'legend': check_legend}, False),
    'media': Leaf(media, 'text', {'h': 'num', 'ratio': 'num'}, False),
    'pull': Leaf(pull, 'text', {}, True),
}
REQUIRED = {'status': ('glyph',), 'level': ('step',), 'limit': ('for',), 'draw': ('w', 'h')}
