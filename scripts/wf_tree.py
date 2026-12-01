"""Trees: the root at the left, one column per level, one row per leaf, right-angle connectors.

The caller hands over nodes: a label, children, and a short line for the right edge of a
leaf's row. This module measures every label with the pinned fonts, gives each level a
column as wide as its widest label, each leaf a row, and each branch a connector whose
upright part runs on the one track of its column. Nothing is searched for, so the same
nodes always give the same tree.

`Outline` lays the same nodes out the other way: a row per node, each level a step
further in, and under each row a line that a reader unfolds.

The page draws the tree from `Tree.data()` and lays the rows out again when a branch is
folded; it uses the widths, columns and gaps computed here and measures nothing itself.
This module knows nodes, not items or screens: the caller decides what a node stands for.
"""
import wf_fonts as fonts
from wf_canvas import CAP_MID, Canvas, Layer, notice_text
from wf_checks import quote
from wf_tokens import DEFAULT_PROFILE, HAIR, INK, MID, MUTE, PAPER, PROFILES, RULE, TOKENS

SIZE, SMALL = TOKENS['document']['scale'][2], TOKENS['document']['scale'][0]     # labels; heads, counts and the line at the right edge
PAD, STRIP = 16, 28     # around the tree; the caption line above a tree that is drawn as a picture
HEAD, TOP = 30, 52      # the rule under the names of the levels; the first row
PITCH = 26              # from one row to the next
BOX, BOX_GAP = 11, 7    # the fold box of a branch, and its distance from the label
LEAD, ARM, CLEAR = 12, 22, 6    # least run from a fold box to the track; from the track to a child's label; where the line stops before it
GAP, STEP = 10, 12      # room above a branch that follows a sibling, and what each level under it adds
TAIL_GAP = 24           # between the widest row and the line at the right edge
LEVELS, LABEL, WIDTH = 5, 300, 1224     # what the layout holds: levels, the width of one label, the width of the tree
FILL = 1440             # the width the page lets a tree take in a wider window: the spare width goes before the line at the right edge
NOTE = TOKENS['document']['scale'][1]   # an outline: the line unfolded under a row
INDENT, LINE = 22, 20                   # from one level to the next; from a row to the line under it
AFTER, LINK_GAP = 10, 16                # from a label to the word after it; from that word to the link that shows with the line
OUTLINE_TOP, OUTLINE_LEVELS = 22, 6     # the first row; the levels an outline holds, since a level costs it one step and not a column


class Node:
    """One node. `tail` is the line at the right edge of a leaf's row; the tree fills in the rest.
    An outline puts `tail` after the label of every node, and also reads `note`, the line
    unfolded under the row, `link`, whether a link ends the row while that line shows, and `bold`."""

    def __init__(self, key, label, tail='', note='', link=False, bold=False):
        self.key, self.label, self.tail = key, str(label), str(tail)
        self.note, self.link, self.bold = str(note), bool(link), bool(bold)
        self.children = []
        self.depth = self.below = 0     # its level from the root; the levels under it
        self.count = 0                  # nodes under it: what a folded branch hides
        self.x = self.y = self.w = self.gap = 0


def _walk(node, depth=0):
    node.depth = depth
    yield node
    for child in node.children:
        yield from _walk(child, depth + 1)


class Tree(Layer):
    """A laid-out tree. `heads` name the levels, `tail_head` the line at the right edge;
    `folded` is what a folded branch says, with {n} for the number of nodes it hides.
    `problems` lists what the layout cannot hold as (kind, node key, detail, fix)."""

    def __init__(self, name, title, root, heads, tail_head='', folded='{n}', notice=''):
        self.name, self.title, self.root = name, title, root
        self.heads, self.tail_head, self.folded = [str(head) for head in heads], str(tail_head), folded
        self.nodes = list(_walk(root))
        self.levels = max(node.depth for node in self.nodes) + 1
        self.problems = []
        self._measure(root)
        self._columns()
        self._rows()
        self._check()
        self.canvas = self._draw(notice)

    def _measure(self, node):
        """Label widths, what each node hides, and the room above a node that follows a sibling."""
        node.w = round(fonts.width(node.label, SIZE, bool(node.children)), 1)
        before = None
        for child in node.children:
            self._measure(child)
            node.below = max(node.below, child.below + 1)
            node.count += child.count + 1
            if before is not None and (child.children or before.children):
                child.gap = GAP + STEP * max(child.below - 1, 0)        # a leaf after a branch must not read as that branch's last row
            before = child
        node.fold = self.folded.replace('{n}', str(node.count)) if node.children else ''
        node.fold_w = round(fonts.width(node.fold, SMALL), 1) if node.fold else 0
        node.tail_w = round(fonts.width(node.tail, SMALL), 1) if node.tail else 0

    def _columns(self):
        """One x per level, and the track on which the connectors into that level turn."""
        widest = [0.0] * self.levels
        for node in self.nodes:
            widest[node.depth] = max(widest[node.depth], node.w + (BOX_GAP + BOX if node.children else 0))
        self.x, self.widest = [PAD], widest
        for depth in range(1, self.levels):
            self.x.append(round(self.x[-1] + widest[depth - 1] + LEAD + ARM))
        self.track = [None] + [x - ARM for x in self.x[1:]]
        for node in self.nodes:
            node.x = self.x[node.depth]
        tail = max([node.tail_w for node in self.nodes] + [fonts.width(self.tail_head, SMALL, True) if self.tail_head else 0])
        rows = max(node.x + node.w for node in self.nodes)
        folds = max([node.x + node.w + BOX_GAP + BOX + CLEAR + node.fold_w for node in self.nodes if node.children] + [0])
        self.w = round(max(rows + (TAIL_GAP + tail if tail else 0), folds) + 2 * PAD)       # a folded branch says its count on its own row

    def _rows(self):
        """A row per leaf; a branch stands on the row of its first child."""
        self._y, first = TOP, [True]

        def place(node, room):
            room = max(room, node.gap)
            if not node.children:
                self._y += 0 if first[0] else PITCH + room
                first[0], node.y = False, self._y
                return
            for i, child in enumerate(node.children):
                place(child, 0 if i else room)
            node.y = node.children[0].y

        place(self.root, 0)
        self.h = self._y + PITCH // 2 + PAD

    def _check(self):
        if self.levels > LEVELS:
            deepest = max(self.nodes, key=lambda node: node.depth)
            self.problems.append(('tree_depth', deepest.key, f'stands on level {self.levels}; the layout holds {LEVELS}',
                                  'take a level out, or draw the deepest branch as a tree of its own'))
        for node in self.nodes:
            if node.w > LABEL:
                self.problems.append(_long(node))
        if self.w > WIDTH and self.levels <= LEVELS:
            column = max(range(self.levels), key=lambda depth: self.widest[depth])
            widest = max((node for node in self.nodes if node.depth == column), key=lambda node: node.w)
            self.problems.append(('text_fit', widest.key, f'the tree is {self.w}px wide, the page holds {WIDTH}px; '
                                  f'this label is the widest of the widest level ({widest.w:.0f}px)',
                                  f'shorten the labels of that level by {self.w - WIDTH}px in all, or take a level out'))

    def _sheet(self, notice):
        """The canvas of the picture, with its caption line: the notice at the left, the name at the right."""
        desk = PROFILES[DEFAULT_PROFILE]
        c = Canvas(self.name, desk, (0, 0, self.w, self.h + STRIP), self.h + STRIP)
        room = self.w - 2 * PAD
        if notice:
            room -= notice_text(c, PAD, PAD + 4, notice, desk) + 24
        if room >= 96:          # a narrow picture keeps the notice and leaves the name out
            c.text(self.w - PAD, PAD + 4, fonts.clip(f'{self.name} · {self.title}', room, SMALL), SMALL, False, MID, 'end', role=None)
        return c

    def box_x(self, node):
        """Left edge of a branch's fold box, on a half pixel so its outline stays sharp."""
        return round(node.x + node.w + BOX_GAP) + 0.5

    def _draw(self, notice):
        """The tree as a picture with everything unfolded: a caption line, the names of the
        levels, connectors, fold boxes, labels and the line at the right edge of each row."""
        c, down = self._sheet(notice), STRIP
        for depth, head in enumerate(self.heads[:self.levels]):
            c.text(self.x[depth], down + HEAD - 10, head, SMALL, True, MID, role=None)
        if self.tail_head:
            c.text(self.w - PAD, down + HEAD - 10, self.tail_head, SMALL, True, MID, 'end', role=None)
        c.line(PAD, down + HEAD + 0.5, self.w - PAD, down + HEAD + 0.5, HAIR)
        for node in self.nodes:
            y = node.y + down
            if node.children:
                x, track, last = self.box_x(node), self.track[node.depth + 1], node.children[-1]
                c.line(x + BOX, y + 0.5, node.children[0].x - CLEAR, y + 0.5, RULE)
                if last.y > node.y:
                    c.line(track + 0.5, y + 0.5, track + 0.5, last.y + down + 0.5, RULE)
                for child in node.children[1:]:
                    c.line(track + 0.5, child.y + down + 0.5, child.x - CLEAR, child.y + down + 0.5, RULE)
                c.rect(x, y - BOX / 2 + 0.5, BOX, BOX, PAPER, MID)
                c.line(x + 3, y + 0.5, x + BOX - 3, y + 0.5, INK, 1.5)      # a minus: the branch is unfolded
            c.text(node.x, y + SIZE * CAP_MID, node.label, SIZE, bool(node.children), INK, role=None)
            if not node.children:       # the rule that ties a leaf to the line at the end of its row
                c.line(node.x, y + PITCH // 2 + 0.5, self.w - PAD, y + PITCH // 2 + 0.5, HAIR)
            if node.tail and not node.children:
                c.text(self.w - PAD, y + SMALL * CAP_MID, node.tail, SMALL, False, MUTE, 'end', role=None)
        return c

    def data(self):
        """What the page needs to draw the tree and to lay its rows out again."""
        return dict(
            w=self.w, h=self.h, fill=FILL, size=SIZE, small=SMALL, pad=PAD, head=HEAD, top=TOP, pitch=PITCH, box=BOX, box_gap=BOX_GAP, clear=CLEAR,
            x=self.x, track=self.track, heads=[[head, round(fonts.width(head, SMALL, True), 1)] for head in self.heads[:self.levels]],
            tail=[self.tail_head, round(fonts.width(self.tail_head, SMALL, True), 1)] if self.tail_head else None,
            nodes=[dict(id=node.key, depth=node.depth, w=node.w, gap=node.gap, y=node.y,
                        **({'fold': [node.fold, node.fold_w]} if node.children else {}),
                        **({'tail': [node.tail, node.tail_w]} if node.tail else {})) for node in self.nodes])

    def image(self, k=1.5):
        """A raster of the whole tree, for a local look."""
        return self._raster(self.h + STRIP, k)


def _long(node, where='in the detail'):
    return ('text_fit', node.key, f'label {quote(node.label)} is {node.w:.0f}px wide, a label holds {LABEL}px',
            f'shorten the label: the full wording belongs {where}')


class Outline(Tree):
    """A tree as an outline: a row per node, each level a step further in than the one above
    it, the word that says what a node is after its label, and under each row a line the
    reader unfolds. The picture shows every line unfolded, as a printed page does. `link`
    is the wording of the link that ends the row of a node which has something to open, for
    as long as its line shows; `folded` is what a folded branch adds to its word, with {n}
    for the nodes it hides."""

    def __init__(self, name, title, root, folded='{n}', link='', notice=''):
        self.link = str(link)
        self.link_w = round(fonts.width(self.link, SMALL), 1) if self.link else 0
        super().__init__(name, title, root, (), '', folded, notice)

    def _measure(self, node):
        node.w = round(fonts.width(node.label, SIZE, node.bold), 1)
        for child in node.children:
            self._measure(child)
            node.below = max(node.below, child.below + 1)
            node.count += child.count + 1
        if node.depth == 1 and node is not self.root.children[0]:
            node.gap = GAP              # the parts of the whole stand a little apart
        node.fold = ' · '.join(filter(None, [node.tail, self.folded.replace('{n}', str(node.count))])) if node.children else ''
        node.fold_w, node.tail_w = (round(fonts.width(text, SMALL), 1) if text else 0 for text in (node.fold, node.tail))
        node.note_w = round(fonts.width(node.note, NOTE), 1) if node.note else 0

    def _columns(self):
        """A level is one step further in; the picture is as wide as its widest row or line."""
        self.x = [PAD + INDENT * depth for depth in range(self.levels)]
        for node in self.nodes:
            node.x = self.x[node.depth]
            at = node.x + BOX + BOX_GAP
            node.row = at + node.w + (AFTER + max(node.tail_w, node.fold_w) if node.tail or node.fold else 0) + \
                (LINK_GAP + self.link_w if node.link else 0)
            node.line = at + node.note_w if node.note else 0
        self.w = round(max(max(node.row, node.line) for node in self.nodes) + PAD)

    def _rows(self):
        """A row per node, in the order of the walk; a line under a row moves the next one down."""
        y, line = OUTLINE_TOP - PITCH, 0
        for node in self.nodes:
            y += PITCH + node.gap + line
            node.y, line = y, LINE if node.note else 0
        self.h = y + line + PITCH // 2 + PAD

    def _check(self):
        deepest = max(self.nodes, key=lambda node: node.depth)
        if deepest.depth >= OUTLINE_LEVELS:
            self.problems.append(('tree_depth', deepest.key, f'stands on level {self.levels}; an outline holds {OUTLINE_LEVELS}',
                                  'take a level out, or leave the deepest nodes to the frames'))
        self.problems += [_long(node, 'in the line under the row') for node in self.nodes if node.w > LABEL]
        widest = max(self.nodes, key=lambda node: max(node.row, node.line))
        if self.w > WIDTH:
            part = f'the line under {quote(widest.label)}' if widest.line > widest.row else f'the row of {quote(widest.label)}'
            self.problems.append(('text_fit', widest.key, f'{part} ends at {self.w - PAD}px, the page holds {WIDTH - PAD}px',
                                  f'shorten it by {self.w - WIDTH}px: a line under a row is one line'))

    def _draw(self, notice):
        """The outline as a picture with every branch and every line unfolded."""
        c, down = self._sheet(notice), STRIP
        for node in self.nodes:
            y, at = node.y + down, node.x + BOX + BOX_GAP
            if node.children:
                trunk = node.x + BOX // 2 + 1.5         # under the middle of the fold box, on a half pixel
                c.line(trunk, y + BOX / 2 + 1.5, trunk, node.children[-1].y + down + 0.5, RULE)
                for child in node.children:             # to the label of a leaf, to the fold box of a branch
                    end = child.x - 3 if child.children else child.x + BOX + BOX_GAP - CLEAR
                    c.line(trunk, child.y + down + 0.5, end, child.y + down + 0.5, RULE)
                c.rect(node.x + 0.5, y - BOX / 2 + 0.5, BOX, BOX, PAPER, MID)
                c.line(node.x + 3.5, y + 0.5, node.x + BOX - 2.5, y + 0.5, INK, 1.5)
            c.text(at, y + SIZE * CAP_MID, node.label, SIZE, node.bold, INK, role=None)
            if node.tail:
                c.text(at + node.w + AFTER, y + SMALL * CAP_MID, node.tail, SMALL, False, MUTE, role=None)
            if node.link:
                x, base = at + node.w + AFTER + node.tail_w + LINK_GAP, y + SMALL * CAP_MID
                c.text(x, base, self.link, SMALL, False, INK, role=None)
                c.line(x, base + 2.5, x + self.link_w, base + 2.5, INK)
            if node.note:
                c.text(at, y + LINE + NOTE * CAP_MID, node.note, NOTE, False, MID, role=None)
        return c

    def data(self):
        return dict(
            w=self.w, h=self.h, size=SIZE, small=SMALL, pad=PAD, top=OUTLINE_TOP, pitch=PITCH, box=BOX, box_gap=BOX_GAP, clear=CLEAR,
            indent=INDENT, after=AFTER, line=LINE, note=NOTE, link=[self.link, self.link_w, LINK_GAP], x=self.x, heads=[], tail=None,
            nodes=[dict(id=node.key, depth=node.depth, w=node.w, gap=node.gap, y=node.y, bold=node.bold,
                        **({'fold': [node.fold, node.fold_w]} if node.children else {}),
                        **({'tail': [node.tail, node.tail_w]} if node.tail else {}),
                        **({'note': [node.note, node.note_w]} if node.note else {}),
                        **({'link': True} if node.link else {})) for node in self.nodes])
