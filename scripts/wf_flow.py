"""Maps: boxes on a declared grid of lanes and columns, joined by arrows.

Nothing is searched for. The outline says which cell holds which node, so an edit moves
only what it names, and the same outline always gives the same map. Arrows run in the
strips between columns and the channels between lanes, on tracks a fixed distance apart,
and each label sits where its arrow leaves its node. The map is routed twice: once to
count the tracks every strip and channel needs, then again at the sizes that follow; the
second pass has to choose what the first one chose.

This module knows boxes, not screens. A node is a box of a given size with a line under
it or lines inside it; the caller decides what a box shows. An arrow that cannot be
placed without touching another arrow, a label or a node is reported and left out.
A diagram of boxes uses the same grid and the same router: its nodes carry a top row and
a label, and some of them stand in a group with an outline and a title.
"""
import bisect

import wf_fonts as fonts
from wf_canvas import ICONS, Canvas, Layer, caps, notice_text
from wf_checks import quote
from wf_tokens import DEFAULT_PROFILE, HAIR, INK, LINE, MID, MUTE, PAPER, PROFILES, TOKENS

TRACK = 8               # least distance between two arrows, and from a track to the side of its strip
APART = 16              # between two tracks of a strip and two rails of a channel: two lines that run on side by side stay two lines
GUTTER, GAP, CHANNEL = 48, 16, 24       # least room between columns, between the nodes of one cell, between lanes
PAD, STRIP = 16, 28     # around the map; the caption line above it
HEAD = 36               # top of a lane: its title, and room for the label of an arrow that leaves a node at its top
OUTLINE = 8             # between the outline of a group and its nodes
TITLE = 20              # the line under a node that names it
TEXT = TOKENS['document']['scale'][0]   # map text is document text: it is read at the size the page is read at
LINE_H = 15
CARD_W, CARD_PAD = 160, 10
SLOT = 16               # distance between arrows that end on one side of a node
LABEL_OFF, LABEL_CLEAR = 6, 10          # from the node to its label, and from the label to the first track
HEAD_L, HEAD_W = 8, 3.5                 # an arrowhead: its length and half its width
STUB_LEAD = 12          # from a label to the stub its arrow ends in
CLEAR = 4               # a corner or an end this close to another arrow would read as a junction
REACH = 5               # what is touched reaches its node's side when it ends this close to it: a dot there would sit on the border
BESIDE = {'tap': 4, 'touch': 8}         # from a node's side to the centre of a mark that stands outside it: the mark's own half width
ROLES = {'text': (False, INK), 'mute': (False, MUTE)}
HEAD_ROW, INNER = 16, 5                 # a box of a diagram: its top row; the second line inside the left edge of a store
GROUP_X = 4             # between the outline of a group of boxes and their sides: less than the way to a label, so the outline cuts none
PORT = 10               # from a corner of a node to the nearest arrow that starts on its side with nothing touched


class Node:
    """One box. `title` is the line under it; `lines` are (text, role) pairs drawn inside a
    box that shows no picture (roles: caps, text, mute); `picture` belongs to the caller.
    The box of a diagram sets `head`, the caps word of its top row ('' for none); its lines
    are then its label, centred under that row. It may also set `badge` (its number),
    `mark` (decision), `fill`, `dash` (it is not there) and `inner` (a second line inside
    its left edge); `pitch`, the distance between the arrows that leave one of its sides,
    wide enough for a label between two of them; and `fan`: an arrow leaves from the part
    of the side that looks toward the lane it leads to."""
    head, badge, mark, fill, dash, inner = None, '', None, PAPER, False, False
    pitch, fan = SLOT, False

    def __init__(self, key, w, h, title='', lines=(), picture=None):
        self.key, self.w, self.h, self.title, self.lines, self.picture = key, w, h, title, list(lines), picture
        self.x = self.y = 0.0


def card(key, parts, limit=3):
    """A text box of the standard width: (node, lines too many). `parts` are (text, role)
    pairs; a `text` part wraps, and more than `limit` of its lines do not fit."""
    lines, over = [], 0
    for text, role in parts:
        if role == 'text':
            wrapped = fonts.wrap(text, CARD_W - 2 * CARD_PAD, TEXT)
            over = max(over, len(wrapped) - limit)
            lines += [(line, role) for line in wrapped[:limit]]
        else:
            lines.append((text, role))
    return Node(key, CARD_W, 2 * CARD_PAD + LINE_H * len(lines), lines=lines), max(over, 0)


class Edge:
    """An arrow from `source` to `target` (node keys).

    anchor   box of what is touched, inside the source, in map units from its corner; None when
             nothing is touched and the arrow starts at the source's side
    mark     tap, touch (another gesture), clock (it happens by itself) or None
    label    one or two lines; back draws the arrow as a return
    stub     the lines of the box the arrow ends in when its target is not on this map
    dashed   the arrow is not there yet, or not always
    shut     the sides of the source ('left', 'right') that what is touched cannot reach without
             crossing something else that can be touched
    name     how a message calls the arrow
    """

    def __init__(self, source, target=None, label=(), anchor=None, mark=None, back=False, stub=None, dashed=False, shut=(), name=''):
        self.source, self.target, self.label, self.anchor = source, target, [str(s) for s in label if s], anchor
        self.mark, self.back, self.stub, self.dashed, self.shut, self.name = mark, back, stub, dashed, shut, name


def _label_w(edge):
    return max([fonts.width(line, TEXT, i == 0) for i, line in enumerate(edge.label)] + [0])


def _stub_size(edge):
    return max(fonts.width(line, TEXT) for line in edge.stub) + 16, LINE_H * len(edge.stub) + 10


def _reserve(edge):
    """Room an arrow needs beside its source before the tracks begin: its label, and its stub."""
    w = _label_w(edge)
    if edge.stub:
        return LABEL_OFF + max(w, 24) + STUB_LEAD + _stub_size(edge)[0] + LABEL_OFF
    return LABEL_OFF + w + LABEL_CLEAR if w else 0


def _extent(count):
    """Room that `count` tracks take, with the clearance on both sides."""
    return 2 * TRACK + APART * (count - 1) if count else 0


class _Plan:
    """What the grid alone decides about an arrow: the sides it uses, the strips it runs in
    and the channels it may cross by."""

    def __init__(self, edge, where, lanes, width):
        r, c, i, n = where[edge.source]
        self.channels, self.v2, self.into, self.refused = [], None, None, None
        if edge.target is None:
            self.out = 'right'
        else:
            tr, tc, ti, tn = where[edge.target]
            if (tr, tc) == (r, c):
                self.out = 'right' if ti > i else 'left'
            else:
                self.out = 'left' if tc < c else 'right'
            self.into = self.out if tc == c and tr != r else 'left' if self.out == 'right' else 'right'
            self.v2 = _strip(tr, tc, ti, tn, self.into)
        self.v1 = _strip(r, c, i, n, self.out)
        if self.v2 not in (None, self.v1) and edge.anchor is not None:
            # an arrow that goes round by a channel leaves by the side its mark is nearer to,
            # so its line does not strike through the rest of the frame
            x, _, w, _ = edge.anchor
            self.out = 'left' if x + w <= width / 2 else 'right' if x >= width / 2 else self.out
            self.v1 = _strip(r, c, i, n, self.out)
        other = 'left' if self.out == 'right' else 'right'
        if self.v2 is not None and (tr, tc) != (r, c) and edge.anchor is not None and self.out in edge.shut and other not in edge.shut \
                and (edge.anchor[0] + edge.anchor[2] / 2 < width / 2) == (other == 'left'):
            # the way to that side crosses another control of the frame and would strike its label out; the other side
            # is the nearer one and the way to it crosses none
            self.out = other
            self.v1 = _strip(r, c, i, n, self.out)
            if tc == c:         # the node above or below: reached on the side the arrow left by
                self.into = self.out
                self.v2 = _strip(tr, tc, ti, tn, self.into)
        self.zone = (self.v1, 0 if self.out == 'right' else 1, r, c)
        if self.v2 is not None and self.v2 != self.v1:
            if tr > r:
                wanted = [tr, r + 1]
            elif tr < r:
                wanted = [tr + 1, r]
            else:               # along one lane: onward over the top, back underneath
                wanted = [r, r + 1] if tc > c else [r + 1, r]
            self.channels = [k for k in dict.fromkeys(wanted) if k in _reach(self.v1, lanes) and k in _reach(self.v2, lanes)]
            if not self.channels:
                self.refused = 'both ends stand inside groups in lanes that do not meet'


def _strip(r, c, i, n, side):
    """The strip beside a node: the gutter of its column, or the gap to its neighbour in the cell."""
    if side == 'right':
        return ('g', c + 1) if i == n - 1 else ('s', r, c, i)
    return ('g', c) if i == 0 else ('s', r, c, i - 1)


def _reach(strip, lanes):
    """The channels a strip opens into: a gutter runs the height of the map, a gap only its lane."""
    return range(lanes + 1) if strip[0] == 'g' else (strip[1], strip[1] + 1)


class _Grid:
    """Where every node, strip and channel is, for a given number of tracks in each."""

    def __init__(self, lanes, plans, tracks, rails):
        columns = max(len(cells) for _, cells in lanes)
        zones = {}                      # (strip, side) -> [(width, lane, column)]
        for plan, edge in plans:
            zones.setdefault(plan.zone[:2], []).append((_reserve(edge), plan.zone[2], plan.zone[3]))
        self.zone, self.x0, self.x1, widths = {}, {}, {}, {}
        for r, (_, cells) in enumerate(lanes):
            for c, cell in enumerate(cells):
                gaps = []
                for i in range(len(cell) - 1):
                    strip = ('s', r, c, i)
                    self.zone[strip] = tuple(max([w for w, _, _ in zones.get((strip, side), [])] + [0]) for side in (0, 1))
                    gaps.append(max(GAP, sum(self.zone[strip]) + _extent(tracks.get(strip, 0))))
                widths[r, c] = (sum(node.w for node in cell) + sum(gaps) + (2 * OUTLINE if len(cell) > 1 else 0), gaps)
        column_w = [max([widths[r, c][0] for r in range(len(lanes)) if (r, c) in widths] + [0]) for c in range(columns)]
        slack = {key: (column_w[key[1]] - w) / 2 for key, (w, _) in widths.items()}
        x, self.column_x = PAD, []
        for g in range(columns + 1):
            strip = ('g', g)        # a label uses the spare room of its own cell before it widens the gutter
            self.zone[strip] = tuple(max([w - slack[r, c] for w, r, c in zones.get((strip, side), [])] + [0]) for side in (0, 1))
            self.x0[strip] = x
            x += max(GUTTER if 0 < g < columns else 0, sum(self.zone[strip]) + _extent(tracks.get(strip, 0)))
            self.x1[strip] = x
            if g < columns:
                self.column_x.append(x)
                x += column_w[g]
        self.w = x + PAD
        y, self.channel_y, self.lane_y, self.lane_h = PAD + STRIP, [], [], []
        for k in range(len(lanes) + 1):
            self.channel_y.append(y)
            y += max(CHANNEL if 0 < k < len(lanes) else 0, _extent(rails.get(k, 0)))
            if k < len(lanes):
                self.lane_y.append(y)
                self.lane_h.append(HEAD + 2 * OUTLINE + max([node.h + (TITLE if node.title else 0)
                                                            for cell in lanes[k][1] for node in cell] + [0]))
                y += self.lane_h[-1]
        self.h = y + PAD
        # the edges of the bands a piece can lie in: down the map channel, lane, channel…; across it gutter, column, gutter…
        self.down = sorted(self.channel_y + self.lane_y)
        self.across = sorted([self.x0['g', g] for g in range(columns + 1)] + self.column_x)
        self.groups = []
        for (r, c), (w, gaps) in widths.items():
            cell, x, top = lanes[r][1][c], self.column_x[c] + slack[r, c], self.lane_y[r] + HEAD
            if len(cell) > 1:
                self.groups.append((x, top, w, max(node.h + (TITLE if node.title else 0) for node in cell) + 2 * OUTLINE))
                x += OUTLINE
            for i, node in enumerate(cell):
                node.x, node.y = x, top + OUTLINE
                x += node.w
                if i < len(gaps):
                    self.x0['s', r, c, i], self.x1['s', r, c, i] = x, x + gaps[i]
                    x += gaps[i]

    def track(self, strip, t):
        return self.x0[strip] + self.zone[strip][0] + TRACK + APART * t

    def rail(self, k, t):
        return self.channel_y[k] + TRACK + APART * t


def _span(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)


class _Drawn:
    """What is already on the map, and what a new piece or label would touch."""

    def __init__(self, bodies, grid):
        self.grid = grid
        self.bodies = bodies            # (x0, y0, x1, y1, name) of every node, the line under it included
        self.pieces = []                # (x0, y0, x1, y1, edge) of every straight piece of an arrow
        self.boxes = []                 # (x0, y0, x1, y1, edge, name) of labels, stubs and lane titles
        self.rims = []                  # (x0, y0, x1, y1) of the sides of group outlines: an arrow may cross one, a label may not lie on it
        self.tracks, self.rails = {}, {}

    def piece(self, a, b, edge, inside=None):
        """What the piece from a to b of `edge` would touch, or None. `inside` names the
        node it starts in."""
        x0, y0, x1, y1 = min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])
        flat = y0 == y1
        for bx0, by0, bx1, by1, name in self.bodies:
            if name != inside and (_span(x0, x1, bx0, bx1) > 0.5 and by0 < y0 < by1 if flat
                                   else _span(y0, y1, by0, by1) > 0.5 and bx0 < x0 < bx1):
                return f'the node {quote(name)}'
        for ox0, oy0, ox1, oy1, other in self.pieces:
            if other is edge:
                continue
            if flat == (oy0 == oy1):
                if flat and abs(y0 - oy0) < TRACK - 0.01 and (self._meet(x0, x1, ox0, ox1, self.grid.across) if self._rail(y0)
                                                               else _span(x0, x1, ox0, ox1) > 0.5) \
                        or not flat and abs(x0 - ox0) < TRACK - 0.01 and self._meet(y0, y1, oy0, oy1, self.grid.down):
                    return f'the arrow {other.name}'
                continue
            hx0, hx1, hy, vx, vy0, vy1 = (x0, x1, y0, ox0, oy0, oy1) if flat else (ox0, ox1, oy0, x0, y0, y1)
            near = hx0 - CLEAR < vx < hx1 + CLEAR and vy0 - CLEAR < hy < vy1 + CLEAR
            if near and not (hx0 + CLEAR <= vx <= hx1 - CLEAR and vy0 + CLEAR <= hy <= vy1 - CLEAR):
                return f'a corner of the arrow {other.name}'
        for bx0, by0, bx1, by1, other, name in self.boxes:      # a piece has no thickness: touching counts
            if other is not edge and _span(x0, x1, bx0 - 2, bx1 + 2) >= 0 and _span(y0, y1, by0 - 2, by1 + 2) >= 0:
                return name
        return None

    def _rail(self, y):
        """Whether a height lies in a channel between lanes, where arrows run on rails."""
        return bisect.bisect_right(self.grid.down, y) % 2 == 1

    @staticmethod
    def _meet(a0, a1, b0, b1, edges):
        """Whether two pieces on one track pass through a common band. Two that only follow
        each other inside one lane or one gutter would read as a single line with a kink."""
        return max(bisect.bisect_right(edges, a0), bisect.bisect_right(edges, b0)) <= \
            min(bisect.bisect_right(edges, a1), bisect.bisect_right(edges, b1))

    def box(self, box, edge):
        """What a label or a stub of `edge` would cover, or None."""
        x0, y0, x1, y1 = box
        for bx0, by0, bx1, by1, name in self.bodies:
            if _span(x0, x1, bx0, bx1) > 0.5 and _span(y0, y1, by0, by1) > 0.5:
                return f'the node {quote(name)}'
        for bx0, by0, bx1, by1, other, name in self.boxes:
            if other is not edge and _span(x0, x1, bx0 - 2, bx1 + 2) > 0 and _span(y0, y1, by0 - 2, by1 + 2) > 0:
                return name
        for ox0, oy0, ox1, oy1, other in self.pieces:
            if other is not edge and _span(x0 - 2, x1 + 2, ox0, ox1) >= 0 and _span(y0 - 2, y1 + 2, oy0, oy1) >= 0:
                return f'the arrow {other.name}'
        for rx0, ry0, rx1, ry1 in self.rims:
            if _span(x0, x1, rx0, rx1) >= 0 and _span(y0, y1, ry0, ry1) >= 0:
                return 'the outline of a group'
        return None

    def crossings(self):
        flat = [p for p in self.pieces if p[1] == p[3]]
        return sum(1 for hx0, hy, hx1, _, a in flat for vx, vy0, _, vy1, b in self.pieces
                   if b is not a and vy0 != vy1 and hx0 < vx < hx1 and vy0 < hy < vy1)


class _Route:
    """One placed arrow: its points, where its label and its stub stand, and the choices made."""

    def __init__(self, edge, plan, mark, points, label, stub, choice):
        self.edge, self.plan, self.mark, self.points, self.label, self.stub, self.choice = edge, plan, mark, points, label, stub, choice


def _starts(edge, node, out, target=None):
    """Where an arrow may leave its node, best first: (x of the mark, x where the line begins, height).

    A mark sits on the facing edge of what is touched, so it never covers the label of a
    control. Where that edge is the node's own side (a row, an action behind a swiped row),
    the mark stands just outside the node, where it covers nothing; a second arrow from
    the same element starts further out, so two marks never touch.
    """
    side = node.x + (node.w if out == 'right' else 0)
    step = 1 if out == 'right' else -1
    if edge.anchor is None:             # nothing is touched: it starts at the middle of the side, clear of what ends at the top
        mid, reach = node.y + node.h / 2, int((node.h / 2 - PORT) // node.pitch)
        heights = [mid] + [mid + node.pitch * i * sign for i in range(1, reach + 1) for sign in (1, -1)]
        if node.fan and target is not None and abs(target.y - node.y) > 0.5:
            heights.sort(key=lambda y: (y - mid) * (1 if target.y < node.y else -1))
        return [(side, side + (16 * step if edge.mark else 0), y) for y in heights]
    ax, ay, aw, ah = edge.anchor
    facing, mid = node.x + ax + (aw if out == 'right' else 0), node.y + ay + ah / 2
    reaches = abs(side - facing) < REACH
    reach = max(int((ah / 2 - 3) // TRACK), 0)
    tries = []
    for i, sign in [(0, 1)] + [(i, sign) for i in range(1, reach + 1) for sign in (1, -1)]:
        x = side + step * (BESIDE.get(edge.mark, 0) + 12 * i) if reaches else facing
        tries.append((x, x, mid + TRACK * i * sign))
    return tries


def _label_box(edge, node, out, y, below):
    w, n = _label_w(edge), len(edge.label)
    side = node.x + (node.w if out == 'right' else 0)
    x0 = side + LABEL_OFF if out == 'right' else side - LABEL_OFF - w
    top = y + 4 if below else y - 4 - LINE_H * n
    return (x0, top, x0 + w, top + LINE_H * n)


def _slots(node):
    return [node.y + SLOT * (i + 1) for i in range(int((node.h - 2 * SLOT) // SLOT) + 1)]


def _place(grid, drawn, edge, plan, nodes):
    """Place one arrow by first fit: the first height, tracks and end that touch nothing.
    Returns a _Route, or what stands in the way of the plainest route, as a clause."""
    source, target = nodes[edge.source], nodes.get(edge.target)
    blocked = []

    def free(points, first):
        for i, (a, b) in enumerate(zip(points, points[1:])):
            hit = drawn.piece(a, b, edge, source.key if first and i == 0 else None)
            if hit:
                blocked.append(f'it would touch {hit}')
                return False
        return True

    for mark_x, line_x, y in _starts(edge, source, plan.out, target):
        label = None
        if edge.label:
            label = next((box for box in (_label_box(edge, source, plan.out, y, below) for below in (False, True))
                          if not drawn.box(box, edge)), None)
            if label is None:
                blocked.append(f'its label would cover {drawn.box(_label_box(edge, source, plan.out, y, False), edge)}')
                continue
        start = (line_x, y)
        if target is None:              # ends in a stub beside the source
            w, h = _stub_size(edge)
            x = source.x + source.w + LABEL_OFF + max(_label_w(edge), 24) + STUB_LEAD
            stub = (x, y - h / 2, x + w, y + h / 2)
            hit = drawn.box(stub, edge)
            if hit or not free([start, (x, y)], True):
                blocked += [f'its stub would cover {hit}'] if hit else []
                continue
            return _Route(edge, plan, mark_x, [start, (x, y)], label, stub, (round(y - source.y, 1), None))
        end_x = target.x + (target.w if plan.into == 'right' else 0)
        straight = plan.v1 == plan.v2 and plan.out != plan.into and target.y + HEAD_W + 1 <= y <= target.y + target.h - HEAD_W - 1
        if straight and free([start, (end_x, y)], True):
            return _Route(edge, plan, mark_x, [start, (end_x, y)], label, None, (round(y - source.y, 1), 'straight'))
        ends = [slot for slot in _slots(target) if abs(slot - y) >= TRACK]
        tracks = [grid.track(plan.v1, t) for t in range(len(drawn.tracks.get(plan.v1, ())) + 1)]
        tracks = [(t, x) for t, x in enumerate(tracks) if free([start, (x, y)], True)]
        for t1, x1 in tracks if plan.v1 == plan.v2 else ():
            for end in ends:
                points = [start, (x1, y), (x1, end), (end_x, end)]
                if free(points[1:], False):
                    return _Route(edge, plan, mark_x, points, label, None, (round(y - source.y, 1), t1, round(end - target.y, 1)))
        for k in plan.channels:         # the channel it should take, on whichever track is free, before the other channel
            for t1, x1 in tracks:
                for rail in range(len(drawn.rails.get(k, ())) + 1):
                    yk = grid.rail(k, rail)
                    if not free([(x1, y), (x1, yk)], False):
                        continue
                    for t2 in range(len(drawn.tracks.get(plan.v2, ())) + 1):
                        x2 = grid.track(plan.v2, t2)
                        if abs(x2 - x1) < TRACK or not free([(x1, yk), (x2, yk)], False):
                            continue
                        for end in ends:
                            points = [start, (x1, y), (x1, yk), (x2, yk), (x2, end), (end_x, end)]
                            if free(points[3:], False):
                                return _Route(edge, plan, mark_x, points, label, None,
                                              (round(y - source.y, 1), t1, k, rail, t2, round(end - target.y, 1)))
    return blocked[0] if blocked else 'no end of its target is free'


def _keep(drawn, route):
    """Record a placed arrow, so that the next ones keep clear of it."""
    edge, points = route.edge, route.points
    for a, b in zip([(route.mark, points[0][1])] + points, points):
        if a != b:
            drawn.pieces.append((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), edge))
    if route.label:
        drawn.boxes.append((*route.label, edge, f'the label of the arrow {edge.name}'))
    if route.stub:
        drawn.boxes.append((*route.stub, edge, f'the stub of the arrow {edge.name}'))
    choice = route.choice
    if len(choice) == 3:
        drawn.tracks.setdefault(route.plan.v1, set()).add(choice[1])
    elif len(choice) == 6:
        drawn.tracks.setdefault(route.plan.v1, set()).add(choice[1])
        drawn.rails.setdefault(choice[2], set()).add(choice[3])
        drawn.tracks.setdefault(route.plan.v2, set()).add(choice[4])


def _lane_titles(lanes, grid):
    """(x, baseline, text, size, box) of each lane's title."""
    out = []
    for (title, _), y in zip(lanes, grid.lane_y):
        if title:
            text, size = caps(title, PROFILES[DEFAULT_PROFILE])
            out.append((PAD, y + 15, text, size, (PAD, y + 4, PAD + fonts.width(text, size, True), y + 19)))
    return out


def _frames(groups, nodes):
    """(x0, y0, x1, y1, title text, its size) of each group of boxes: the outline round its nodes, and its title above the top left corner."""
    out = []
    for title, keys in groups:
        held = [nodes[key] for key in keys]
        text, size = caps(title, PROFILES[DEFAULT_PROFILE])
        out.append((min(n.x for n in held) - GROUP_X, min(n.y for n in held) - OUTLINE, max(n.x + n.w for n in held) + GROUP_X,
                    max(n.y + n.h for n in held) + OUTLINE, text, size))
    return out


def _pass(lanes, plans, nodes, tracks, rails, groups=()):
    """Route every arrow on the grid that these track counts give."""
    grid = _Grid(lanes, plans, tracks, rails)
    drawn = _Drawn([(n.x, n.y, n.x + n.w, n.y + n.h + (TITLE if n.title else 0), n.key) for n in nodes.values()], grid)
    drawn.boxes += [(*box, None, 'the title of a lane') for *_, box in _lane_titles(lanes, grid)]
    for x0, y0, x1, y1, *_ in _frames(groups, nodes):
        drawn.rims += [(x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)]
    routes, refused = [], []
    for plan, edge in plans:
        found = plan.refused or _place(grid, drawn, edge, plan, nodes)
        if isinstance(found, str):
            refused.append((edge, found))
            continue
        _keep(drawn, found)
        routes.append(found)
    return grid, drawn, routes, refused


class Map(Layer):
    """A laid-out map: sizes, nodes at their places, the display list of everything that is
    not a picture, and the arrows that could not be placed."""

    def __init__(self, name, title, lanes, edges, notice='', groups=()):
        self.name, self.title, self.frames = name, title, groups
        self.nodes = {node.key: node for _, cells in lanes for cell in cells for node in cell}
        where = {node.key: (r, c, i, len(cell)) for r, (_, cells) in enumerate(lanes)
                 for c, cell in enumerate(cells) for i, node in enumerate(cell)}
        plans = [(_Plan(edge, where, len(lanes), self.nodes[edge.source].w), edge) for edge in edges]
        most, most_rails = {}, {}       # an upper bound: every arrow on a track of its own
        for plan, _ in plans:
            for strip in {plan.v1, plan.v2} - {None}:
                most[strip] = most.get(strip, 0) + 1
            for k in plan.channels:
                most_rails[k] = most_rails.get(k, 0) + 1
        _, drawn, first, refused = _pass(lanes, plans, self.nodes, most, most_rails, groups)
        used = ({strip: max(ts) + 1 for strip, ts in drawn.tracks.items()}, {k: max(ts) + 1 for k, ts in drawn.rails.items()})
        # an arrow refused at the generous sizes stays out: at the final sizes it has no track to be tried on
        kept = [(plan, edge) for plan, edge in plans if all(edge is not other for other, _ in refused)]
        grid, drawn, self.routes, late = _pass(lanes, kept, self.nodes, *used, groups)
        self.problems = [(f'edge {edge.name}', f'cannot be placed: {why}', None) for edge, why in refused + late]
        if [route.choice for route in first] != [route.choice for route in self.routes]:
            self.problems.append(('routing', 'the second pass chose other tracks than the first',
                                  'report it: one outline gave two layouts'))
        self.w, self.h, self.groups = grid.w, grid.h, grid.groups
        self.crossings = drawn.crossings()
        self.tracks = sum(used[0].values()) + sum(used[1].values())
        self.canvas = self._draw(lanes, grid, notice)

    def _draw(self, lanes, grid, notice):
        """The display list: the caption line, lanes, groups, text boxes, names, then arrows,
        marks and labels over them. Pictures are not drawn here."""
        desk = PROFILES[DEFAULT_PROFILE]
        c = Canvas(self.name, desk, (0, 0, self.w, self.h), self.h)
        if notice:
            notice_text(c, PAD, PAD + 12, notice, desk)
        c.text(self.w - PAD, PAD + 12, fonts.clip(f'{self.name} · {self.title}', self.w / 2, TEXT), TEXT, False, MID, 'end', role=None)
        for y in grid.lane_y:
            c.line(PAD, y + 0.5, self.w - PAD, y + 0.5, HAIR)
        for x, baseline, text, size, _ in _lane_titles(lanes, grid):
            c.text(x, baseline, text, size, True, MID, role=None)
        for x, y, w, h in grid.groups:
            c.rect(x, y, w, h, None, HAIR)
        for x0, y0, x1, y1, text, size in _frames(self.frames, self.nodes):
            c.rect(x0, y0, x1 - x0, y1 - y0, None, HAIR)
            c.text(x0, y0 - 5, text, size, True, MID, role=None)
        for node in self.nodes.values():
            if node.title:
                c.text(node.x, node.y + node.h + 14, fonts.clip(node.title, node.w, TEXT), TEXT, False, INK, role=None)
            if node.head is not None:
                self._box(c, node, desk)
                continue
            if node.lines:
                c.rect(node.x, node.y, node.w, node.h, PAPER, LINE, 1.2)
            for i, (text, role) in enumerate(node.lines):
                shown, size = caps(text, desk) if role == 'caps' else (text, TEXT)
                bold, color = (True, MID) if role == 'caps' else ROLES[role]
                c.text(node.x + CARD_PAD, node.y + CARD_PAD + LINE_H * i + 11, shown, size, bold, color, role=None)
        for route in self.routes:
            if route.stub:
                x0, y0, x1, y1 = route.stub
                c.rect(x0, y0, x1 - x0, y1 - y0, PAPER, MID, 1, True)
                for i, line in enumerate(route.edge.stub):
                    c.text(x0 + 8, y0 + 5 + LINE_H * i + 11, line, TEXT, False, MUTE if i else INK, role=None)
        for route in self.routes:
            self._arrow(c, route)
        for route in self.routes:
            self._mark(c, route)
            edge = route.edge
            if route.label:
                x0, y0, x1, _ = route.label
                for i, line in enumerate(edge.label):
                    w = fonts.width(line, TEXT, i == 0)
                    c.text(x1 - w if route.plan.out == 'left' else x0, y0 + LINE_H * i + 11, line, TEXT, i == 0,
                           MUTE if i else INK, role=None)
        return c

    @staticmethod
    def _box(c, node, desk):
        """The box of a diagram: a top row with its number, its mark and the word for what it
        is, and its label centred in the room under that row. Dashed when it is not there."""
        c.rect(node.x, node.y, node.w, node.h, node.fill, MID if node.dash else LINE, 1 if node.dash else 1.2, node.dash)
        if node.inner:
            c.line(node.x + INNER, node.y, node.x + INNER, node.y + node.h, LINE, 1.2)
        x = node.x + CARD_PAD
        if node.badge:      # bold digits and no ink box: an arrow that ends near the corner stays clear
            x += c.text(x, node.y + 13, node.badge, TEXT, True, INK, role=None) + 6
        if node.mark == 'decision':
            c.poly([(x, node.y + 8.5), (x + 4.5, node.y + 4), (x + 9, node.y + 8.5), (x + 4.5, node.y + 13)], None, INK, 1.2, True)
            x += 14
        if node.head:
            text, size = caps(node.head, desk)
            c.text(x, node.y + 12, text, size, True, MID, role=None)
        top = node.y + (HEAD_ROW if node.badge or node.head or node.mark else 0)
        top += (node.y + node.h - top - LINE_H * len(node.lines)) / 2
        for i, (text, role) in enumerate(node.lines):
            c.text(node.x + CARD_PAD, top + LINE_H * i + 11, text, TEXT, *ROLES[role], role=None)

    @staticmethod
    def _arrow(c, route):
        """A line with a paper edge, so it stays whole across a frame and across another line,
        and its head: solid for a step onward, open for a return. Dashed when it is not there."""
        points, back = list(route.points), route.edge.back
        (px, py), (x, y) = points[-2], points[-1]
        dx, dy = (1 if x > px else -1 if x < px else 0), (1 if y > py else -1 if y < py else 0)
        shaft = points[:-1] + [(x - dx * (0 if back else HEAD_L - 1), y - dy * (0 if back else HEAD_L - 1))]
        c.poly(shaft, stroke=PAPER, sw=3)
        if route.edge.dashed:
            for a, b in zip(shaft, shaft[1:]):
                c.line(*a, *b, MID if back else INK, 1 if back else 1.2, True)
        else:
            c.poly(shaft, stroke=MID if back else INK, sw=1 if back else 1.2)
        wings = [(x - dx * HEAD_L - dy * HEAD_W, y - dy * HEAD_L - dx * HEAD_W), (x, y),
                 (x - dx * HEAD_L + dy * HEAD_W, y - dy * HEAD_L + dx * HEAD_W)]
        if back:
            c.poly(wings, stroke=MID, sw=1)
        else:
            c.poly(wings, INK, None, 0, True)

    def _mark(self, c, route):
        """What starts an arrow: a dot where a finger taps, a ringed dot for another gesture, a
        clock at the node's side when nothing is touched."""
        edge, (x, y) = route.edge, route.points[0]
        node = self.nodes[edge.source]
        if edge.mark == 'clock':
            x = node.x + (node.w + 8 if route.plan.out == 'right' else -8)
            c.circle(x, y, 7, PAPER, None, 0)
            ICONS['clock'](c, x, y, INK)
        elif edge.mark == 'touch':
            c.circle(x, y, 7, PAPER, None, 0)
            ICONS['touch'](c, x, y, INK)
        elif edge.mark == 'tap':
            c.circle(x, y, 3, INK, PAPER, 1)

    def image(self, picture, k=1):
        """A raster of the whole map. `picture(node, k)` returns the image a node shows at that
        scale, or None for a node that is all text."""
        shown = ((picture(node, k), node.x, node.y) for node in self.nodes.values())
        return self._raster(self.h, k, [(image, x, y) for image, x, y in shown if image is not None])
