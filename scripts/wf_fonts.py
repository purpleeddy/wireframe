"""Text measuring with pinned font files.

Frames are laid out from measured widths, so the font files are checked against
font_pins.json (file hash, then probe widths) before anything is measured. Pillow's
BASIC layout is forced: with RAQM the same file can measure differently per machine.
Mono text is plain arithmetic and needs no font file.
"""
import functools
import hashlib
import json
import pathlib
import unicodedata

from PIL import ImageFont

PINS = json.loads((pathlib.Path(__file__).resolve().parent / 'font_pins.json').read_text(encoding='utf-8'))
OVERSAMPLE = 8          # measure at 8x so widths carry sub-pixel precision
MONO_LATIN, MONO_WIDE = 0.6, 1.0
ELLIPSIS = '…'

_paths = {}


class FontError(Exception):
    """The fonts cannot be trusted for measuring."""


def _wanted(folder):
    return (f'fonts_dir {folder} needs the unmodified Pretendard-Regular.woff2 and Pretendard-Bold.woff2 '
            f'of {PINS["release"]} (web/static/woff2 in the release archive, {PINS["source"]})')


def use(fonts_dir):
    """Load and verify the pinned fonts from the configuration's fonts_dir."""
    folder = pathlib.Path(fonts_dir)
    for weight, pin in PINS['files'].items():
        path = folder / pin['file']
        if not path.is_file():
            raise FontError(f'{pin["file"]} is missing: {_wanted(folder)}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != pin['sha256']:
            raise FontError(f'{pin["file"]} is another file than the pinned one: {_wanted(folder)}')
        _paths[weight] = str(path)
    face.cache_clear()
    width.cache_clear()
    try:
        face(12)
    except OSError as error:        # FreeType built without Brotli cannot read WOFF2
        _paths.clear()
        raise FontError(f'Pillow cannot open the WOFF2 faces ({error}): its FreeType needs Brotli support. '
                        'Install a Pillow wheel from PyPI (python3 -m pip install --upgrade Pillow), '
                        'or build FreeType with Brotli') from error
    for probe in PINS['probes']:
        got = width(probe['text'], probe['size'], probe['bold'])
        if abs(got - probe['width']) > PINS['tolerance']:
            raise FontError(f'probe {probe["text"]!r} measures {got:.3f}, pinned {probe["width"]:.3f}: '
                            'this Pillow build lays text out differently')


def files(fonts_dir):
    """(CSS weight, file) of the two measured faces, for a document that embeds them."""
    return [(weight, fonts_dir / PINS['files'][name]['file']) for weight, name in ((400, 'regular'), (700, 'bold'))]


@functools.lru_cache(maxsize=None)
def face(px, bold=False):
    """A font object at a pixel size."""
    if not _paths:
        raise FontError('fonts are not loaded: call use(fonts_dir) first')
    return ImageFont.truetype(_paths['bold' if bold else 'regular'], px, layout_engine=ImageFont.Layout.BASIC)


def _wide(ch):
    return unicodedata.east_asian_width(ch) in 'WF'


@functools.lru_cache(maxsize=65536)
def width(text, size, bold=False, mono=False):
    """Width of one run in frame units."""
    if mono:
        return size * sum(MONO_WIDE if _wide(ch) else MONO_LATIN for ch in text)
    return face(round(size * OVERSAMPLE), bold).getlength(text) / OVERSAMPLE


def _split(word, room, size, bold):
    """Break one over-long word by character: unspaced CJK runs and long identifiers."""
    parts, line = [], ''
    for ch in word:
        if line and width(line + ch, size, bold) > room:
            parts.append(line)
            line = ch
        else:
            line += ch
    return parts + [line]


def wrap(text, room, size, bold=False):
    """Greedy word wrap; returns the lines."""
    lines, line = [], ''
    for word in str(text).split():
        candidate = f'{line} {word}' if line else word
        if width(candidate, size, bold) <= room:
            line = candidate
            continue
        if line:
            lines.append(line)
        pieces = _split(word, room, size, bold) if width(word, size, bold) > room else [word]
        lines += pieces[:-1]
        line = pieces[-1]
    return lines + [line] if line else lines


def clip(text, room, size, bold=False, mono=False):
    """Cut a run to fit and end it with an ellipsis."""
    if width(text, size, bold, mono) <= room:
        return text
    while text and width(text + ELLIPSIS, size, bold, mono) > room:
        text = text[:-1]
    return text.rstrip() + ELLIPSIS
