"""One display list per frame and its two outputs.

A Canvas records primitives, the boxes of every text run and control, and the numbered
elements. The same list becomes the SVG that ships and a PNG used only to look at a
frame locally. Text is measured when it is drawn, so fit, bounds and overlap are
checked here instead of by eye.
"""
import contextlib
import math
from html import escape

from PIL import Image, ImageDraw

import wf_fonts as fonts
from wf_checks import Problem, quote
from wf_tokens import CAPTION, GRABBER, HAIR, INK, LINE, MID, MONO, MUTE, PAPER, RULE, SANS, SEL

DASH = (4, 3)
ASCENT, DESCENT = 0.8, 0.25     # text extent around its baseline, as a share of the size
CAP_MID = 0.36                  # baseline offset that centres capitals on a line
SLIVER = 16                     # an element cut by a window counts as in view when this much of it shows
SUPER = 4                       # a raster is painted this many times larger and reduced, so strokes keep their ratios


def caps(text, profile):
    """A label's text and size. Latin is upper-cased at the caps size; other scripts have no
    capitals, so they stay as written one size up."""
    text = str(text)
    return (text.upper(), profile.caps) if _latin(text) else (text, profile.small)


def _latin(text):
    """True when every letter has capitals to set: Latin, as far as caps labels go."""
    return all(ord(ch) < 0x250 for ch in text if ch.isalpha())


def notice_text(c, x, y, notice, profile):
    """The invented-data notice at the left of a caption line, set as a caps label; returns its width."""
    text, size = caps(notice, profile)
    c.text(x, y, text, size, True, MID, role=None)
    return fonts.width(text, size, True)


class Canvas:
    def __init__(self, screen, profile, clip=None, height=None):
        self.screen = screen
        self.p = profile          # the canvas profile: sizes come from here, never from literals
        self.k = profile.k        # glyph scale of the profile
        self.height = height or profile.height      # a full-length render is taller than the profile's canvas
        self.clip = clip or (0, 0, profile.width, self.height)       # x0, y0, x1, y1 this layer may draw in
        self.zone = ''
        self.span = None          # (inner x, inner width, outer x, outer width) of the band being drawn
        self.surface = 'page'     # what this layer is: page, sheet or dialog
        self.app = {}             # navigation facts a navbar or a tabbar draws from
        self.ops = []
        self.text_boxes = []
        self.control_boxes = []
        self.hits = []            # (x0, y0, x1, y1, name, soft): what a finger or a pointer acts on
        self.elements = []
        self.focused = []         # (x, y, w, h, in full view) of fields drawn with the caret
        self.primary = []         # (box, zone, label) of primary buttons
        self.dismisses = 0        # controls marked as closing this surface
        self.back = False         # a navbar drew the way back
        self.problems = []
        self.copy = []            # (role, text) pairs read by the text lint
        self.named = {}           # node name -> (x, y, w, h), used to anchor popovers
        self._fills = 0           # depth of sel or soft fills being drawn on
        self._ref_count = {}
        self._windows = []        # windows being drawn through, innermost last
        self._glyphs = 0          # depth of glyphs being drawn
        self._whole = 0           # depth of rows that run past the edge: a control cut there is no target

    def problem(self, kind, where, detail, fix=None):
        subject = f'zone {quote(self.zone)} › {where}' if self.zone else where
        self.problems.append(Problem(kind, self.screen, subject, detail, fix))

    def _outside(self, x0, y0, x1, y1, slack=0.5):
        if self._windows:       # a window cuts what leaves it; nothing can be out of bounds behind it
            return False
        cx0, cy0, cx1, cy1 = self.clip
        return x0 < cx0 - slack or y0 < cy0 - slack or x1 > cx1 + slack or y1 > cy1 + slack

    def _seen(self, x0, y0, x1, y1):
        """The part of a box that shows through the open windows, or None when none of it does."""
        for wx0, wy0, wx1, wy1 in self._windows:
            x0, y0, x1, y1 = max(x0, wx0), max(y0, wy0), min(x1, wx1), min(y1, wy1)
        return (x0, y0, x1, y1) if x1 - x0 > 0.5 and y1 - y0 > 0.5 else None

    @contextlib.contextmanager
    def window(self, x, y, w, h):
        """Draw through a window: what falls outside it is cut, as content is under a fixed bar.
        Text, controls and elements are recorded by the part that shows, or not at all."""
        outer, self.ops = self.ops, []
        self._windows.append((x, y, x + w, y + h))
        try:
            yield
        finally:
            self._windows.pop()
            inner, self.ops = self.ops, outer
            self.ops.append(('clip', x, y, w, h, inner))

    @contextlib.contextmanager
    def on_fill(self, active=True):
        """Draw on a sel or soft fill. Mute text is too faint there, so it is set in mid."""
        self._fills += bool(active)
        try:
            yield
        finally:
            self._fills -= bool(active)

    @contextlib.contextmanager
    def glyph(self):
        """Draw a glyph: its strokes take the weight the profile gives glyphs."""
        self._glyphs += 1
        try:
            yield
        finally:
            self._glyphs -= 1

    def _sw(self, sw):
        return self.p.stroke(sw) if self._glyphs else sw

    @contextlib.contextmanager
    def running(self, x, y, w, h):
        """Draw a row that runs on past this window. What the edge cuts still shows, as the
        hint that the row scrolls, but it is not a target until it is scrolled into view."""
        self._whole += 1
        try:
            with self.window(x, y, w, h):
                yield
        finally:
            self._whole -= 1

    # ---- primitives ---------------------------------------------------
    def rect(self, x, y, w, h, fill=None, stroke=LINE, sw=1, dash=False):
        self.ops.append(('rect', x, y, w, h, fill, stroke, self._sw(sw), dash))

    def line(self, x1, y1, x2, y2, stroke=RULE, sw=1, dash=False):
        self.ops.append(('line', x1, y1, x2, y2, stroke, self._sw(sw), dash))

    def circle(self, cx, cy, r, fill=None, stroke=LINE, sw=1):
        self.ops.append(('circle', cx, cy, r, fill, stroke, self._sw(sw)))

    def poly(self, points, fill=None, stroke=LINE, sw=1, closed=False):
        self.ops.append(('poly', list(points), fill, stroke, self._sw(sw), closed))

    def text(self, x, y, s, size=None, bold=False, color=INK, anchor='start', mono=False,
             room=None, role='data', owner='text'):
        """Draw one run with its baseline at y. `room` is the width it must fit."""
        s, size = str(s), size or self.p.body
        if self._fills and color == MUTE:
            color = MID
        w = fonts.width(s, size, bold, mono)
        if room is not None and w > room + 0.5:
            self.problem('text_fit', f'{owner} {quote(s)}', f'text {w:.1f}px, room {room:.1f}px')
        x0 = x - {'start': 0, 'middle': w / 2, 'end': w}[anchor]
        if self._outside(x0, y - size * ASCENT, x0 + w, y + size * DESCENT):
            cx0, cy0, cx1, cy1 = self.clip
            self.problem('text_bounds', f'{owner} {quote(s)}',
                         f'spans x {x0:.0f}–{x0 + w:.0f}, y {y - size * ASCENT:.0f}–{y + size * DESCENT:.0f}; '
                         f'allowed x {cx0:.0f}–{cx1:.0f}, y {cy0:.0f}–{cy1:.0f}')
        self.ops.append(('text', x0, y, s, size, bold, color, mono, w))
        seen = self._seen(x0, y - size * 0.74, x0 + w, y + size * 0.2)
        if s.strip() and seen:
            self.text_boxes.append((*seen, s))
            if role:
                self.copy.append((role, s))
        return w

    # ---- registries ---------------------------------------------------
    def control(self, x, y, w, h, name):
        """Record a control's box for bounds and overlap checks."""
        if self._outside(x, y, x + w, y + h):
            self.problem('control_bounds', f'control {quote(name)}',
                         f'box x {x:.0f}–{x + w:.0f}, y {y:.0f}–{y + h:.0f} leaves the drawable area')
        seen = self._seen(x, y, x + w, y + h)
        if seen:
            self.control_boxes.append((*seen, name))

    def focus(self, x, y, w, h):
        """Record the field the keyboard types into, and whether all of it shows."""
        seen = self._seen(x, y, x + w, y + h)
        whole = seen is not None and seen[2] - seen[0] > w - 0.5 and seen[3] - seen[1] > h - 0.5
        self.focused.append((x, y, w, h, whole))

    def hit(self, x, y, w, h, name, soft=False):
        """Record the box a finger or a pointer acts on. `soft` marks a text link, which may
        be smaller than a touch target when it has room around it."""
        seen = self._seen(x, y, x + w, y + h)
        if seen and (not self._whole or seen[2] - seen[0] > w - 0.5):
            self.hits.append((*seen, str(name), soft))

    def element(self, ref, box, links=()):
        """Register a referenced component; the build numbers elements in reading order."""
        x, y, w, h = box
        if w <= 0 or h <= 0 or self._outside(x, y, x + w, y + h, slack=1):
            self.problem('element_bounds', f'ref {quote(ref)}',
                         f'box x {x:.0f}–{x + w:.0f}, y {y:.0f}–{y + h:.0f} leaves the drawable area')
        count = self._ref_count[ref] = self._ref_count.get(ref, 0) + 1     # counted in view or not, so a key means one element
        seen = self._seen(x, y, x + w, y + h)
        if seen and seen[2] - seen[0] >= min(w, SLIVER) and seen[3] - seen[1] >= min(h, SLIVER):
            box = (seen[0], seen[1], seen[2] - seen[0], seen[3] - seen[1])
            self.elements.append(dict(key=ref if count == 1 else f'{ref}#{count}', ref=ref, zone=self.zone,
                                      box=[round(v, 1) for v in box], links=list(links)))

    def cover(self, x, y, w, h, fill=PAPER):
        """Paint an opaque box over what is drawn. Text and controls under it can no longer
        be read or touched, so they leave the collision lists."""
        def under(b):
            return min(b[2], x + w) - max(b[0], x) > 0 and min(b[3], y + h) - max(b[1], y) > 0
        self.text_boxes = [b for b in self.text_boxes if not under(b)]
        self.control_boxes = [b for b in self.control_boxes if not under(b)]
        self.hits = [b for b in self.hits if not under(b)]
        self.rect(x, y, w, h, fill, LINE, 1.2)

    # ---- collision checks ---------------------------------------------
    def overlaps(self):
        """Text on text, control on control, and text running into a control it is not inside."""
        out = []

        def report(kind, a, b, dx, dy):
            out.append(Problem(kind, self.screen, f'{quote(a)} and {quote(b)}', f'overlap {dx:.1f}×{dy:.1f}px'))

        def pairs(boxes, kind, min_x, min_y):
            boxes = sorted(boxes)
            for i, a in enumerate(boxes):
                for b in boxes[i + 1:]:
                    if b[0] >= a[2]:
                        break
                    dx, dy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                    if dx > min_x and dy > min_y:
                        report(kind, a[4], b[4], dx, dy)

        pairs(self.text_boxes, 'text_overlap', 1.5, 2)
        pairs(self.control_boxes, 'control_overlap', 1, 1)
        for t in self.text_boxes:
            for c in self.control_boxes:
                dx, dy = min(t[2], c[2]) - max(t[0], c[0]), min(t[3], c[3]) - max(t[1], c[1])
                inside = t[0] >= c[0] - 0.5 and t[2] <= c[2] + 0.5 and t[1] >= c[1] - 3 and t[3] <= c[3] + 3
                if dx > 1.5 and dy > 2 and not inside:
                    report('text_crosses_control', t[4], c[4], dx, dy)
        return out


# ---- glyphs: vector paths, so no icon font is needed ---------------------
def _glyph(draw):
    """A glyph function. On a touch canvas glyphs are one and a half times as large, and a
    stroke that stayed as it was would be thinner than the stems of the text beside it."""
    def drawn(c, *args, **kwargs):
        with c.glyph():
            return draw(c, *args, **kwargs)
    return drawn


@_glyph
def chevron(c, cx, cy, direction='down', s=3.5, color=LINE):
    points = {'down': [(cx - s, cy - s / 2), (cx, cy + s / 2), (cx + s, cy - s / 2)],
              'up': [(cx - s, cy + s / 2), (cx, cy - s / 2), (cx + s, cy + s / 2)],
              'right': [(cx - s / 2, cy - s), (cx + s / 2, cy), (cx - s / 2, cy + s)],
              'left': [(cx + s / 2, cy - s), (cx - s / 2, cy), (cx + s / 2, cy + s)]}[direction]
    c.poly(points, stroke=color, sw=1.2)


@_glyph
def tick(c, cx, cy, s=4, color=LINE):
    c.poly([(cx - s, cy), (cx - s / 3, cy + s * 0.75), (cx + s, cy - s * 0.75)], stroke=color, sw=1.5)


@_glyph
def cross(c, cx, cy, s=3.5, color=LINE):
    c.line(cx - s, cy - s, cx + s, cy + s, color, 1.2)
    c.line(cx - s, cy + s, cx + s, cy - s, color, 1.2)


def _back(c, cx, cy, color, k=1):
    c.line(cx - 5.5 * k, cy, cx + 5.5 * k, cy, color, 1.2)
    c.poly([(cx - 1.5 * k, cy - 4 * k), (cx - 5.5 * k, cy), (cx - 1.5 * k, cy + 4 * k)], stroke=color, sw=1.2)


def _search(c, cx, cy, color, k=1):
    c.circle(cx - 1 * k, cy - 1 * k, 4 * k, None, color, 1.2)
    c.line(cx + 2 * k, cy + 2 * k, cx + 5.5 * k, cy + 5.5 * k, color, 1.2)


def _info(c, cx, cy, color, k=1):
    c.circle(cx, cy, 5.5 * k, PAPER, color, 1)
    c.line(cx, cy - 0.8 * k, cx, cy + 2.8 * k, color, 1.2)
    c.line(cx, cy - 3.2 * k, cx, cy - 2.2 * k, color, 1.2)


def _calendar(c, cx, cy, color, k=1):
    c.rect(cx - 5.5 * k, cy - 4.5 * k, 11 * k, 10 * k, None, color)
    c.line(cx - 5.5 * k, cy - 1.5 * k, cx + 5.5 * k, cy - 1.5 * k, color)
    c.line(cx - 2.5 * k, cy - 6.5 * k, cx - 2.5 * k, cy - 3.5 * k, color, 1.2)
    c.line(cx + 2.5 * k, cy - 6.5 * k, cx + 2.5 * k, cy - 3.5 * k, color, 1.2)


def _clock(c, cx, cy, color, k=1):
    c.circle(cx, cy, 5.5 * k, None, color, 1.2)
    c.poly([(cx, cy - 3.2 * k), (cx, cy), (cx + 2.4 * k, cy + 1.4 * k)], stroke=color, sw=1.2)


def _file(c, cx, cy, color, k=1):
    x, y = cx - 5 * k, cy - 7 * k
    c.poly([(x, y), (x + 6.5 * k, y), (x + 10 * k, y + 3.5 * k), (x + 10 * k, y + 14 * k), (x, y + 14 * k)], PAPER, color, 1, True)
    c.poly([(x + 6.5 * k, y), (x + 6.5 * k, y + 3.5 * k), (x + 10 * k, y + 3.5 * k)], stroke=color)


def _folder(c, cx, cy, color, k=1):
    x, y = cx - 6.5 * k, cy - 5 * k
    c.poly([(x, y), (x + 5 * k, y), (x + 6.5 * k, y + 2 * k), (x + 13 * k, y + 2 * k), (x + 13 * k, y + 10 * k), (x, y + 10 * k)],
           PAPER, color, 1, True)


def _bell(c, cx, cy, color, k=1):
    c.poly([(cx - 6 * k, cy + 3.5 * k), (cx - 5 * k, cy + 2 * k), (cx - 5 * k, cy - 2 * k), (cx - 3.5 * k, cy - 5 * k),
            (cx, cy - 6.5 * k), (cx + 3.5 * k, cy - 5 * k), (cx + 5 * k, cy - 2 * k), (cx + 5 * k, cy + 2 * k),
            (cx + 6 * k, cy + 3.5 * k)], PAPER, color, 1.2, True)
    c.line(cx - 2 * k, cy + 6 * k, cx + 2 * k, cy + 6 * k, color, 1.2)


def _user(c, cx, cy, color, k=1):
    r, head, m = (6.5, 2.1, 0.87) if c.p.touches else (7.5, 2.4, 1)        # drawn large it would outgrow the glyphs beside it
    c.circle(cx, cy, r * k, PAPER, color, 1.2)
    c.circle(cx, cy - 2 * m * k, head * k, None, color, 1.2)
    c.poly([(cx - 4.6 * m * k, cy + 5.4 * m * k), (cx - 3 * m * k, cy + 2.6 * m * k), (cx, cy + 1.8 * m * k),
            (cx + 3 * m * k, cy + 2.6 * m * k), (cx + 4.6 * m * k, cy + 5.4 * m * k)], stroke=color, sw=1.2)


def _more(c, cx, cy, color, k=1):
    for dx in (-5, 0, 5):
        c.circle(cx + dx * k, cy, 1.3 * k, color, None, 0)


def _plus(c, cx, cy, color, k=1):
    c.line(cx - 4.5 * k, cy, cx + 4.5 * k, cy, color, 1.5)
    c.line(cx, cy - 4.5 * k, cx, cy + 4.5 * k, color, 1.5)


def _touch(c, cx, cy, color, k=1):
    """A touch point: the mark for a gesture that is not a plain tap."""
    c.circle(cx, cy, 5.5 * k, None, color, 1.2)
    c.circle(cx, cy, 2.2 * k, color, None, 0)


def _external(c, cx, cy, color, k=1):
    """Leaves the app: a box with an arrow going out of its corner."""
    c.poly([(cx + 1 * k, cy - 5 * k), (cx - 5.5 * k, cy - 5 * k), (cx - 5.5 * k, cy + 5.5 * k), (cx + 5 * k, cy + 5.5 * k),
            (cx + 5 * k, cy - 1 * k)], stroke=color, sw=1.2)
    c.line(cx - 0.5 * k, cy + 0.5 * k, cx + 6 * k, cy - 6 * k, color, 1.2)
    c.poly([(cx + 2 * k, cy - 6 * k), (cx + 6 * k, cy - 6 * k), (cx + 6 * k, cy - 2 * k)], stroke=color, sw=1.2)


ICONS = {name: _glyph(draw) for name, draw in {
    'back': _back, 'search': _search, 'info': _info, 'calendar': _calendar, 'clock': _clock, 'file': _file,
    'folder': _folder, 'bell': _bell, 'user': _user, 'more': _more, 'plus': _plus, 'touch': _touch, 'external': _external,
    'close': lambda c, cx, cy, color, k=1: cross(c, cx, cy, (4.5 if c.p.touches else 4) * k, color),
    'check': lambda c, cx, cy, color, k=1: tick(c, cx, cy, 4.5 * k, color),
    'chevron-down': lambda c, cx, cy, color, k=1: chevron(c, cx, cy, 'down', 4 * k, color),
    'chevron-up': lambda c, cx, cy, color, k=1: chevron(c, cx, cy, 'up', 4 * k, color),
    'chevron-left': lambda c, cx, cy, color, k=1: chevron(c, cx, cy, 'left', 4 * k, color),
    'chevron-right': lambda c, cx, cy, color, k=1: chevron(c, cx, cy, 'right', 4 * k, color),
}.items()}
STATE_R = 4.5           # radius the state glyphs are written at, and their least


def state_radius(size):
    """A state glyph is sized by the text beside it, so it stays inside the height of a capital."""
    return max(STATE_R, 0.3 * size)


def _progress(c, cx, cy, r):
    c.circle(cx, cy, r, PAPER, LINE, 1.2)
    half = [(cx + r * math.sin(a), cy - r * math.cos(a)) for a in (i * math.pi / 8 for i in range(9))]
    c.poly(half, LINE, None, 0, True)


def _attention(c, cx, cy, r):
    k = r / STATE_R
    c.rect(cx - r, cy - r, 2 * r, 2 * r, PAPER, LINE, 1.5)
    c.line(cx, cy - 2.6 * k, cx, cy + 0.8 * k, LINE, 1.5)
    c.line(cx, cy + 2.2 * k, cx, cy + 3 * k, LINE, 1.5)


def _failed(c, cx, cy, r):
    c.circle(cx, cy, r, PAPER, LINE, 1.2)
    cross(c, cx, cy, 2.2 * r / STATE_R)


# A state is never colour: each one is a distinct shape, always drawn next to its word.
STATES = {
    'done': lambda c, cx, cy, r: c.circle(cx, cy, r, LINE, LINE),
    'progress': _progress,
    'attention': _attention,
    'failed': _failed,
    'none': lambda c, cx, cy, r: c.circle(cx, cy, r, PAPER, MUTE, 1.2),
    'na': lambda c, cx, cy, r: c.line(cx - r, cy, cx + r, cy, MUTE, 1.2),
}


@_glyph
def state_glyph(c, kind, cx, cy, r=STATE_R):
    STATES[kind](c, cx, cy, r)


def badge(c, cx, cy, value):
    """A count on a glyph: an ink box with paper digits, or a plain dot for "something new"."""
    if value is True:
        c.circle(cx, cy, 4, INK, None, 0)
        return
    s, size = str(value), c.p.caps
    w = max(fonts.width(s, size, True) + 8, 16)
    c.rect(cx - w / 2, cy - 8, w, 16, INK, None)
    c.text(cx, cy + size * CAP_MID, s, size, True, PAPER, 'middle', role='data', owner='badge')


# ---- system surfaces: drawn by the engine, never placed by a spec ------------------
def system_bars(c):
    """What the system keeps for itself, text-free: the marks of a status row in the top
    inset and the home bar in the bottom one."""
    p, side = c.p, c.p.margin[1]
    if p.top:
        y = round(p.top / 2) + 1        # the middle of the inset, where a status row stands: lower, the marks read as stray lines of the app
        c.line(side + 8, y, side + 40, y, RULE, 3)
        for far, near in ((66, 54), (48, 36), (30, 8)):
            c.line(p.width - side - far, y, p.width - side - near, y, RULE, 3)
    if p.bottom:
        y, half = c.height - min(p.bottom / 2, 10), round(p.width * 0.17)
        c.line(p.width / 2 - half, y, p.width / 2 + half, y, MID, 3)


def keyboard(c, kind, word, part=None):
    """The system keyboard: keys without letters, and the return key with its word, which
    is product copy. It covers the bottom inset; the home bar is drawn over it. `part`
    gives the return key its note and the links it performs."""
    p = c.p
    number = kind == 'number'
    h, side, gap, pitch = p.keyboard[kind], 4, 6, 56 if number else 54
    tall = 48 if number else pitch - gap * 2        # the keys of a number pad are larger
    top, w = c.height - h, p.width - 8
    # One grey block with paper keys on it. Outlined keys on a pale block read as a form of empty fields.
    c.rect(0, top, p.width, h, HAIR, None)
    c.line(0, top, p.width, top, RULE)
    size = p.small

    def key(x, y, kw, fill=PAPER):
        c.rect(x, y, kw, tall, fill, None)

    def enter(x, y, kw):
        key(x, y, kw, SEL)
        c.text(x + kw / 2, y + tall / 2 + size * CAP_MID, word, size, True, INK, 'middle',
               room=kw - 8, role='label', owner='return key')
        c.hit(x, y, kw, tall, word)
        if (part or {}).get('ref'):
            c.element(part['ref'], (x, y, kw, tall), part.get('links', ()))

    if number:
        kw = (w - 2 * gap) / 3
        for row in range(4):
            for col in range(3):
                x, y = side + col * (kw + gap), top + pitch - tall + row * pitch
                if (row, col) == (3, 2):
                    enter(x, y, kw)
                else:
                    key(x, y, kw, SEL if (row, col) == (3, 0) else PAPER)
        return
    for x in (p.width / 3, p.width * 2 / 3):        # the row of suggestions above the keys
        c.line(x, top + 12, x, top + 28, RULE)
    top += 40
    u = (w - 9 * gap) / 10
    for col in range(10):
        key(side + col * (u + gap), top + gap, u)
    for col in range(9):
        key(side + (u + gap) / 2 + col * (u + gap), top + gap + pitch, u)
    wide = 1.5 * u + gap / 2
    key(side, top + gap + 2 * pitch, wide, SEL)
    key(side + w - wide, top + gap + 2 * pitch, wide, SEL)
    for col in range(7):
        key(side + 1.5 * (u + gap) + col * (u + gap), top + gap + 2 * pitch, u)
    last = max(2.5 * u + 2 * gap, fonts.width(word, size, True) + 20)
    key(side, top + gap + 3 * pitch, 2.5 * u + 2 * gap, SEL)
    key(side + 2.5 * u + 3 * gap, top + gap + 3 * pitch, w - 2.5 * u - last - 4 * gap)
    enter(side + w - last, top + gap + 3 * pitch, last)


def grabber(c, x, y, w):
    """The handle at the top of a bottom sheet: it says the sheet can be dragged away."""
    c.line(x + w / 2 - 18, y + GRABBER / 2, x + w / 2 + 18, y + GRABBER / 2, RULE, 3)


def fold_mark(c, y):
    """Where the first screen ends on a full-length frame: a dashed line with a notch at
    each edge. Dashed, because it is not a line of the product."""
    w = c.p.width
    c.line(0, y, w, y, MID, 1, True)
    c.poly([(0, y - 5), (7, y), (0, y + 5)], MID, None, 0, True)
    c.poly([(w, y - 5), (w - 7, y), (w, y + 5)], MID, None, 0, True)


# ---- SVG ------------------------------------------------------------------
def _n(value):
    return f'{value:.1f}'.rstrip('0').rstrip('.')


def _paint_attrs(fill, stroke, sw, dash):
    out = f' fill="{fill or "none"}"'
    if stroke and sw:
        out += f' stroke="{stroke}" stroke-width="{sw:g}"'
        if dash:
            out += f' stroke-dasharray="{DASH[0]} {DASH[1]}"'
    return out


def _svg_ops(ops, windows=None):
    """`windows` counts the clip paths of one SVG, so each window gets its own id."""
    out, windows = [], [0] if windows is None else windows
    for op in ops:
        kind = op[0]
        if kind == 'clip':
            _, x, y, w, h, inner = op
            windows[0] += 1
            out.append(f'<clipPath id="w{windows[0]}"><rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}"/>'
                       f'</clipPath><g clip-path="url(#w{windows[0]})">')
            out.append(_svg_ops(inner, windows) + '</g>')
        elif kind == 'rect':
            _, x, y, w, h, fill, stroke, sw, dash = op
            out.append(f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}"'
                       f'{_paint_attrs(fill, stroke, sw, dash)}/>')
        elif kind == 'line':
            _, x1, y1, x2, y2, stroke, sw, dash = op
            out.append(f'<path d="M{_n(x1)} {_n(y1)}L{_n(x2)} {_n(y2)}"{_paint_attrs(None, stroke, sw, dash)}/>')
        elif kind == 'circle':
            _, cx, cy, r, fill, stroke, sw = op
            out.append(f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(r)}"{_paint_attrs(fill, stroke, sw, False)}/>')
        elif kind == 'poly':
            _, points, fill, stroke, sw, closed = op
            d = 'M' + 'L'.join(f'{_n(x)} {_n(y)}' for x, y in points) + ('Z' if closed else '')
            out.append(f'<path d="{d}"{_paint_attrs(fill, stroke, sw, False)}/>')
        else:
            out.append(_svg_text(*op[1:]))
    return ''.join(out)


def _svg_text(x0, y, s, size, bold, color, mono, w):
    """Every run carries its measured length, so geometry holds when the viewer falls back to another font."""
    attrs = f'x="{_n(x0)}" y="{_n(y)}" font-size="{size:g}" fill="{color}"'
    if bold:
        attrs += ' font-weight="700"'
    if mono:
        attrs += f' font-family="{escape(MONO)}" xml:space="preserve"'
    return (f'<text {attrs} textLength="{_n(w)}" lengthAdjust="spacingAndGlyphs">'
            f'{escape(s, quote=False)}</text>')


def caption_strip(profile, notice, name):
    """The strip above every frame: a notice on the left when the data is invented, the frame's
    id and title on the right. It sits outside the border so it cannot pass for product.
    Returns (ops, height): on a canvas too narrow for one line the two parts are stacked,
    and the notice wraps before it would be cut."""
    small = CAPTION['name']
    notice, size = str(notice), small
    if _latin(notice):       # capitals where the script has them, as a caps label
        notice, size = notice.upper(), CAPTION['notice']
    room = profile.width - 2
    name = fonts.clip(name, room, small)
    stacked = bool(notice) and fonts.width(notice, size, True) + fonts.width(name, small) + 24 > room
    lines = fonts.wrap(notice, room, size, True) if stacked else []
    strip = Canvas('', profile, (0, 0, profile.width, profile.caption + profile.caption_line * len(lines)))
    base = profile.caption - 12
    if stacked:
        for i, line in enumerate(lines):
            strip.text(1, base - 6 + i * profile.caption_line, line, size, True, MID, role=None)
        strip.text(1, base - 6 + len(lines) * profile.caption_line, name, small, False, MID, role=None)
        return strip.ops, profile.caption + profile.caption_line * len(lines)
    if notice:
        strip.text(1, base, notice, size, True, MID, role=None)
    strip.text(profile.width - 1, base, name, small, False, MID, 'end', role=None)
    return strip.ops, profile.caption


def to_svg(fg, title, strip, under=None, panel=None):
    """The shipped frame. `strip` is the caption strip (None draws the canvas alone), `under`
    the dimmed screen a sheet or a dialog opens over and `panel` the box of that surface."""
    w, h = fg.p.width, fg.height
    strip_ops, top = strip or ((), 0)
    windows = [0]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h + top}" viewBox="0 0 {w} {h + top}" '
             f'role="img" font-family="{escape(SANS)}">',
             f'<title>{escape(title)}</title>',
             f'<rect width="{w}" height="{h + top}" fill="{PAPER}"/>',
             _svg_ops(strip_ops),
             f'<g transform="translate(0 {top})">']
    if under is not None:
        parts.append(f'<g opacity="{fg.p.dim:g}">{_svg_ops(under.ops, windows)}</g>')
        parts.append(f'<rect width="{w}" height="{h}" fill="{INK}" opacity="{fg.p.wash:g}"/>')
        x, y, pw, ph = panel
        parts.append(f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(pw)}" height="{_n(ph)}" fill="{PAPER}" '
                     f'stroke="{LINE}" stroke-width="1.2"/>')
    parts.append(_svg_ops(fg.ops, windows))
    parts.append(f'<rect x=".6" y=".6" width="{w - 1.2:g}" height="{h - 1.2:g}" fill="none" '
                 f'stroke="{LINE}" stroke-width="1.2"/>')
    parts.append('</g></svg>')
    return ''.join(parts)


def layer_svg(c, title, width):
    """A display list as a drawing with no background and no border: what lies over the
    pictures of a map."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{_n(width)}" height="{_n(c.height)}" '
            f'viewBox="0 0 {_n(width)} {_n(c.height)}" role="img" font-family="{escape(SANS)}">'
            f'<title>{escape(title)}</title>{_svg_ops(c.ops)}</svg>')


# ---- raster: a local look at the same display list --------------------------
def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _stroke_line(draw, a, b, color, width, dash, k):
    if not dash:
        draw.line([a, b], fill=color, width=width)
        return
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    if not length:
        return
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    on, off = DASH[0] * k, DASH[1] * k
    at = 0
    while at < length:
        end = min(at + on, length)
        draw.line([(a[0] + ux * at, a[1] + uy * at), (a[0] + ux * end, a[1] + uy * end)], fill=color, width=width)
        at += on + off


def _paint(image, ops, k):
    draw = ImageDraw.Draw(image)
    for op in ops:
        kind = op[0]
        if kind == 'clip':
            _, x, y, w, h, inner = op
            layer = image.copy()
            _paint(layer, inner, k)
            box = (max(round(x * k), 0), max(round(y * k), 0), min(round((x + w) * k), image.width), min(round((y + h) * k), image.height))
            if box[2] > box[0] and box[3] > box[1]:
                image.paste(layer.crop(box), box[:2])
        elif kind == 'rect':
            _, x, y, w, h, fill, stroke, sw, dash = op
            box = [x * k, y * k, (x + w) * k, (y + h) * k]
            if fill:
                draw.rectangle(box, fill=_rgb(fill))
            if stroke and sw:
                corners = [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
                for a, b in zip(corners, corners[1:] + corners[:1]):
                    _stroke_line(draw, a, b, _rgb(stroke), max(1, round(sw * k)), dash, k)
        elif kind == 'line':
            _, x1, y1, x2, y2, stroke, sw, dash = op
            _stroke_line(draw, (x1 * k, y1 * k), (x2 * k, y2 * k), _rgb(stroke), max(1, round(sw * k)), dash, k)
        elif kind == 'circle':
            _, cx, cy, r, fill, stroke, sw = op
            draw.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k],
                         fill=_rgb(fill) if fill else None,
                         outline=_rgb(stroke) if stroke and sw else None, width=max(1, round(sw * k)) if sw else 0)
        elif kind == 'poly':
            _, points, fill, stroke, sw, closed = op
            scaled = [(x * k, y * k) for x, y in points]
            if fill:
                draw.polygon(scaled, fill=_rgb(fill))
            if stroke and sw:
                draw.line(scaled + (scaled[:1] if closed else []), fill=_rgb(stroke), width=max(1, round(sw * k)))
        else:
            _, x0, y, s, size, bold, color, mono, _w = op
            font = fonts.face(size * k, bold)       # the exact size: a rounded one would set text wider or narrower than measured
            if not mono:
                draw.text((x0 * k, y * k), s, font=font, fill=_rgb(color), anchor='ls')
                continue
            at = x0
            for ch in s:      # mono has no font file: each character sits centred in its fixed advance
                advance = fonts.width(ch, size, mono=True)
                draw.text(((at + advance / 2) * k, y * k), ch, font=font, fill=_rgb(color), anchor='ms')
                at += advance


class Layer:
    """A drawing laid out on its own canvas (a tree, a map): `canvas`, `title` and width `w` are set by the subclass.
    Its SVG has no background, since the page puts the pictures under it."""

    def svg(self):
        return layer_svg(self.canvas, self.title, self.w)

    def _raster(self, height, k, pictures=()):
        """The display list over white, with the pictures (image, x, y) pasted under it first."""
        image = Image.new('RGB', (round(self.w * k), round(height * k)), PAPER)
        for shown, x, y in pictures:
            image.paste(shown, (round(x * k), round(y * k)))
        _paint(image, self.canvas.ops, k)
        return image


def to_image(fg, strip, under=None, panel=None, k=1.5):
    """Raster of the display list. Diagnostic only: it is not a browser rendering. It is
    painted several times larger and reduced: painted at its own size, strokes round to
    whole pixels, so a hairline weighs as much as an outline and every curve is stepped."""
    w, h = fg.p.width, fg.height
    strip_ops, top = strip
    size, strip_h, k = (round(w * k) * SUPER, round(h * k) * SUPER), round(top * k) * SUPER, k * SUPER
    frame = Image.new('RGB', size, PAPER)
    if under is not None:
        back = Image.new('RGB', frame.size, PAPER)
        _paint(back, under.ops, k)
        frame = Image.blend(frame, back, fg.p.dim)
        frame = Image.blend(frame, Image.new('RGB', frame.size, INK), fg.p.wash)
        x, y, pw, ph = panel
        _paint(frame, [('rect', x, y, pw, ph, PAPER, LINE, 1.2, False)], k)
    _paint(frame, fg.ops, k)
    _paint(frame, [('rect', 0.6, 0.6, w - 1.2, h - 1.2, None, LINE, 1.2, False)], k)
    image = Image.new('RGB', (size[0], size[1] + strip_h), PAPER)
    _paint(image, strip_ops, k)
    image.paste(frame, (0, strip_h))
    return image.reduce(SUPER)


MARK = 24               # a shape smaller than this is a glyph or a mark of a line of text, not a part of the layout


def _extent(op):
    """x0, y0, x1, y1 of a text run or of a small shape; None for anything larger."""
    kind = op[0]
    if kind == 'text':
        _, x0, base, _, size, _, _, _, run = op
        return x0, base - size * ASCENT, x0 + run, base + size * DESCENT
    if kind == 'rect':
        box = (op[1], op[2], op[1] + op[3], op[2] + op[4])
    elif kind == 'line':
        box = (min(op[1], op[3]), min(op[2], op[4]), max(op[1], op[3]), max(op[2], op[4]))
    elif kind == 'circle':
        box = (op[1] - op[3], op[2] - op[3], op[1] + op[3], op[2] + op[3])
    else:
        xs, ys = [point[0] for point in op[1]], [point[1] for point in op[1]]
        box = (min(xs), min(ys), max(xs), max(ys))
    return box if box[2] - box[0] < MARK and box[3] - box[1] < MARK else None


def uncut(ops, panel, height, lines=None):
    """The display list of the screen under a sheet or a dialog, without what a level edge of
    the panel would slice: a run of text, a glyph, and the marks that stood on the line of
    such a run. Half a line of letters reads as a fault of the drawing; a line that is gone
    is not missed on a dimmed screen."""
    x, y, w, h = panel
    edges = [edge for edge in (y, y + h) if 0 < edge < height]

    def sliced(box):
        return box[0] < x + w and box[2] > x and any(box[1] < edge < box[3] for edge in edges)

    def runs(listed):
        for op in listed:
            if op[0] == 'clip':
                yield from runs(op[5])
            elif op[0] == 'text' and sliced(_extent(op)):
                yield _extent(op)[1::2]

    lines = list(runs(ops)) if lines is None else lines
    kept = []
    for op in ops:
        if op[0] == 'clip':
            kept.append((*op[:5], uncut(op[5], panel, height, lines)))
            continue
        box = _extent(op)
        if box and (sliced(box) or op[0] != 'text' and any(top < (box[1] + box[3]) / 2 < bottom for top, bottom in lines)):
            continue
        kept.append(op)
    return kept
