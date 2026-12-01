"""Design tokens. Engine constants and the shell's CSS variables both come from assets/tokens.json."""
import json
import pathlib

ASSETS = pathlib.Path(__file__).resolve().parent.parent / 'assets'
TOKENS = json.loads((ASSETS / 'tokens.json').read_text(encoding='utf-8'))

GREY = TOKENS['grey']
INK, LINE, MID, MUTE, RULE = (GREY[k] for k in ('ink', 'line', 'mid', 'mute', 'rule'))
DIS, HAIR, SEL, SOFT, PAPER = (GREY[k] for k in ('dis', 'hair', 'sel', 'soft', 'paper'))
STROKES = tuple(TOKENS['stroke'])
SANS, MONO = TOKENS['font']['sans'], TOKENS['font']['mono']
DIM, WASH = TOKENS['frame']['dim'], TOKENS['frame']['wash']
CAPTION = TOKENS['frame']['caption']    # type sizes of the caption strip: it belongs to the paper, so every canvas sets it alike

ROLES = ('caps', 'small', 'sub', 'body', 'strong', 'title')      # what a type size is for; a profile gives each its size
GLYPH_BASE = 12         # the size glyph geometry is written at; a profile's "glyph" scales it
GRABBER = 20            # the row at the top of a bottom sheet that holds its grabber


class Profile:
    """A canvas profile: every size a frame is drawn with. Components read sizes from the
    profile of the canvas they draw on, so another canvas is another entry in tokens.json."""

    def __init__(self, name, data):
        self.name = name
        self.input, self.platform = data['input'], data.get('platform')
        self.touch = data.get('touch', 0)               # least side of a touch target; 0 on a pointer canvas
        self.width, self.height = data['width'], data['height']
        self.caption, self.caption_line = data['caption'], data['caption_line']
        self.margin = data['margin']                    # zone padding: vertical, horizontal
        kinds = data['type']
        self.caps, self.small, self.body, self.strong, self.title = (
            kinds[role] for role in ('caps', 'small', 'body', 'strong', 'title'))
        self.sub = kinds.get('sub', self.small)         # the line under a body line
        self.scale = tuple(sorted(set(kinds.values())))
        self.k = data['glyph'] / GLYPH_BASE             # glyphs, check boxes and their offsets grow by this
        self.row, self.row_two, self.head = data['row'], data['row_two'], data['head']
        self.control, self.control_small = data['control'], data['control_small']
        self.row_gap, self.col_gap, self.panel_pad = data['row_gap'], data['col_gap'], data['panel_pad']
        # rhythm of a column: after a label, before the label of the next group, beside a rule. Unset, every gap is the column's
        self.label_gap, self.group_gap, self.rule_gap = (data.get(key, self.col_gap) for key in ('label_gap', 'group_gap', 'rule_gap'))
        self.surface_pad = data.get('surface_pad')      # padding of a bottom sheet or a dialog; unset, that of a zone
        self.dim, self.wash = data.get('dim', DIM), data.get('wash', WASH)      # how far the screen under a sheet or a dialog steps back
        self.glyph_step = data.get('glyph_step', 0)     # weights a glyph stroke gains, so a larger glyph is as heavy as the text beside it
        insets = data.get('insets', {})
        self.top, self.bottom = insets.get('top', 0), insets.get('bottom', 0)       # what the system keeps
        self.bar, self.tabbar = data.get('bar'), data.get('tabbar')
        self.keyboard = data.get('keyboard', {})
        self.sheet, self.dialog = data['sheet'], data['dialog']

    def size(self, value, default=None):
        """A type size as a spec gives it: a step of the scale, or the name of a role."""
        if value is None:
            return default or self.body
        return getattr(self, value) if isinstance(value, str) else value

    @property
    def touches(self):
        return self.input == 'touch'

    def stroke(self, weight):
        """The weight a glyph stroke is drawn at on this canvas: a step or more up the five weights, never a new one."""
        if not self.glyph_step or weight not in STROKES[:3]:
            return weight
        return STROKES[STROKES.index(weight) + self.glyph_step]

    def safe(self, keyboard=None):
        """x0, y0, x1, y1 an app may draw in: inside the insets and above the keyboard."""
        below = self.keyboard[keyboard] if keyboard else self.bottom
        return 0, self.top, self.width, self.height - below

    def sheet_box(self):
        """The panel of a side sheet: a fixed share of the canvas."""
        x = round(self.width * (1 - self.sheet['size'] / 100))
        return x, 0, self.width - x, self.height


def _resolve(raw):
    """Profiles with `extends` filled in from their parent. Nested objects merge key by key;
    every other value replaces its parent's."""
    done = {}

    def one(name, trail=()):
        if name in done:
            return done[name]
        if name in trail or name not in raw:
            raise ValueError(f'tokens.json: canvas {trail[-1] if trail else name!r} extends {name!r}, '
                             + ('which extends it back' if name in trail else 'which is not a canvas'))
        data = dict(raw[name])
        parent = data.pop('extends', None)
        if parent is not None:
            merged = dict(one(parent, (*trail, name)))
            for key, value in data.items():
                merged[key] = {**merged[key], **value} if isinstance(value, dict) and isinstance(merged.get(key), dict) else value
            data = merged
        done[name] = data
        return data

    return {name: one(name) for name in raw}


CANVAS = _resolve(TOKENS['canvas'])
PROFILES = {name: Profile(name, data) for name, data in CANVAS.items()}
DEFAULT_PROFILE = next(iter(PROFILES))


CARDS_BELOW = TOKENS['document']['cards_below']     # viewport width under which list rows become cards


def css_variables():
    """The :root block the shell stylesheet builds on."""
    doc = TOKENS['document']
    pairs = [(f'--{name}', value) for name, value in GREY.items()]
    pairs += [('--sans', SANS), ('--mono', MONO), ('--radius', f"{doc['radius']}px"),
              ('--base', f"{doc['base']}px"), ('--leading', str(doc['leading'])), ('--title', doc['title'])]
    pairs += [(f'--s{size}', f'{size}px') for size in doc['scale']]
    return ':root{' + ';'.join(f'{k}:{v}' for k, v in pairs) + '}'
