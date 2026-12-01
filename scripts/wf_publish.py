"""Publish: one self-contained HTML file, inspected before it is written.

The file carries the stylesheet, the shell, the page kits of the formats in use, the
document data and every frame once. `inspect` reads a finished file back the way a
stranger would: its structure, the integrity of its data, and whether anything in it
points outside itself or back to where its sources live.
"""
import base64
import hashlib
import html as markup
import json
import re
import subprocess

import wf_spec
from wf_tokens import ASSETS, CARDS_BELOW, css_variables

WARN_FRAMES, WARN_BYTES = 120, 4 * 1024 * 1024
MAX_FRAMES, MAX_BYTES = 300, 15 * 1024 * 1024          # above these a review copy is refused
DATA_BLOCK = re.compile(r'<script type="application/json" id="wf-data">(.*?)</script>', re.S)
RUN = re.compile(r'<text[^>]*>([^<]*)</text>')
FACE = re.compile(r'@font-face\{font-family:[\w -]+;font-weight:\d+;src:url\(data:font/woff2;base64,[A-Za-z0-9+/=]+\) format\("woff2"\)\}')
PAYLOAD = re.compile(r'data:font/woff2;base64,[A-Za-z0-9+/=]+')
SUBSET_SECONDS = 120


class SubsetFailed(Exception):
    """The subsetting command of the configuration did not give a face."""


def drawings(data):
    """Every drawing a document shows as an image: its frames, and the drawing over each map and diagram."""
    outline = data.get('outline', {})
    return [*data.get('frames', {}).values(), *(held['overlay'] for part, key in (('wireflow', 'maps'), ('flow', 'diagrams'))
                                               for held in (outline.get(part) or {}).get(key, []))]


def embed(data, command, faces, family, scratch):
    """Cut each measured face down to the characters the drawings use, with the command the
    configuration names, and put the result into the data as one style sheet. The command is a
    list of arguments; `{font}`, `{text}` and `{out}` stand for the face, a file of the
    characters, and the file to write. Returns the bytes the faces add.

    Without this a reader who does not have the measuring face sees another one squeezed
    or stretched to the measured widths; whole faces would cost more than every frame."""
    used = ''.join(sorted({ch for svg in drawings(data) for run in RUN.findall(svg) for ch in markup.unescape(run)}))
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / 'characters.txt').write_text(used, encoding='utf-8')
    rules, added = [], 0
    for weight, source in faces:
        out = scratch / f'subset-{weight}.woff2'
        out.unlink(missing_ok=True)
        places = {'{font}': str(source), '{text}': str(scratch / 'characters.txt'), '{out}': str(out)}
        argv = [places.get(part, part) for part in command]
        try:
            done = subprocess.run(argv, capture_output=True, text=True, timeout=SUBSET_SECONDS)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise SubsetFailed(f'the subsetting command could not run: {error}') from error
        if done.returncode or not out.is_file() or not out.stat().st_size:
            raise SubsetFailed(f'the subsetting command gave no face for weight {weight} (exit {done.returncode}): '
                               f'{(done.stderr or done.stdout).strip()[:200]}')
        face = out.read_bytes()
        added += len(face)
        rules.append(f'@font-face{{font-family:{family};font-weight:{weight};src:url(data:font/woff2;base64,'
                     f'{base64.b64encode(face).decode("ascii")}) format("woff2")}}')
    data['fonts'] = ''.join(rules)
    return added

# What must not be fetched when the file is opened, or must not leave the machine. A site adds its own
# patterns (home folders, note links, metadata of its notes app) through the configuration's leak_patterns.
LEAKS = {
    'file_url': re.compile(r'file:/', re.I),
    'fetch': re.compile(r'''\b(?:src|href|action|poster)\s*=\s*["']?\s*(?:[a-z][a-z0-9+.-]*:)?//|url\(\s*["']?\s*(?:https?:)?//'''
                        r'''|@import|\bfetch\s*\(|XMLHttpRequest|sendBeacon|\bWebSocket\s*\(|\bEventSource\s*\(|\bimport\s*\(''', re.I),
    'secret': re.compile(r'''-----BEGIN [A-Z ]*PRIVATE KEY-----|\bAKIA[0-9A-Z]{16}\b|\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}'''
                         r'''|(?:api[_-]?key|secret|token|passw(?:or)?d)["']?\s*[:=]\s*["']?[A-Za-z0-9_\-+/=]{16,}''', re.I),
}
ACTIVE_SVG = re.compile(r'<script|<foreignObject|<image|<use|\bhref\s*=|\son\w+\s*=', re.I)
OUTSIDE_TAGS = re.compile(r'<(?:iframe|object|embed|base|form)\b|<script\b[^>]*\bsrc\s*=|<link\b(?![^>]*href="data:)', re.I)


def js_json(value):
    """Compact JSON that is safe to put inside a script element."""
    text = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    return text.replace('</', '<\\/').replace('<!--', '<\\!--').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')


def assemble(data):
    """The HTML of one document. Only the page kits of the formats it uses are inlined."""
    kits = list(dict.fromkeys(kit for name in data['project']['formats'] for kit in wf_spec.FORMATS[name]['kit']))
    sheets, scripts = (['shell' + kind, *(kit for kit in kits if kit.endswith(kind))] for kind in ('.css', '.js'))
    css = css_variables() + ''.join((ASSETS / name).read_text(encoding='utf-8') for name in sheets).replace('{{cards}}', str(CARDS_BELOW))
    scripts = [(ASSETS / name).read_text(encoding='utf-8') for name in scripts]
    parts = dict(lang=data['project']['locale'], title=_escape(data['project']['title']), css=css, data=js_json(data),
                 js='\n'.join(scripts + ['WF.start();']).replace('</script', '<\\/script'))
    template = (ASSETS / 'shell.html').read_text(encoding='utf-8')
    return re.sub(r'\{\{(lang|title|css|data|js)\}\}', lambda m: parts[m.group(1)], template)


def _escape(text):
    return str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


class Inspection:
    def __init__(self):
        self.problems, self.warnings, self.leaks = [], [], {}
        self.frames = self.items = self.diagrams = self.bytes = 0
        self.fonts = 0          # bytes of the embedded faces, as the file carries them

    @property
    def over_review_limit(self):
        return self.frames > MAX_FRAMES or self.bytes > MAX_BYTES


def inspect(html, private=(), extra=()):
    """Read a published file back. `private` lists strings that must not appear in it,
    such as the locations its sources point to; `extra` adds (name, pattern) leak checks
    from the configuration to the core ones."""
    found = Inspection()
    found.bytes = len(html.encode('utf-8'))
    # The bytes of an embedded face are not text: read as text they would now and then spell a path. They are
    # taken out before the screen, and the entry that holds them is checked to hold nothing else.
    read = PAYLOAD.sub('data:font/woff2;base64,', html)
    for kind, pattern in [*extra, *LEAKS.items()]:
        count = len(pattern.findall(read))
        if count:
            found.leaks[kind] = found.leaks.get(kind, 0) + count
    pointers = sum(html.count(text) for text in private if text)
    if pointers:
        found.leaks['source_location'] = pointers
    if OUTSIDE_TAGS.search(html):
        found.problems.append('the page has an element that loads or posts outside the file')
    blocks = DATA_BLOCK.findall(html)
    if len(blocks) != 1:
        found.problems.append(f'expected one data block, found {len(blocks)}')
        return found
    try:
        data = json.loads(blocks[0])
    except json.JSONDecodeError as error:
        found.problems.append(f'the data block is not valid JSON: {error.msg}')
        return found
    _integrity(data, found)
    fonts = data.get('fonts', '')
    found.fonts = len(fonts)
    if not isinstance(fonts, str) or FACE.sub('', fonts):
        found.problems.append('fonts: the entry holds more than faces embedded as data')
    found.frames, found.items = len(data.get('frames', {})), len(data.get('items', {}))
    found.diagrams = len((data.get('outline', {}).get('flow') or {}).get('diagrams', []))
    if found.frames > WARN_FRAMES or found.bytes > WARN_BYTES:
        found.warnings.append(f'large document: {found.frames} frames, {found.bytes / 1048576:.1f} MB '
                              f'(comfortable up to {WARN_FRAMES} frames or {WARN_BYTES // 1048576} MB)')
    return found


def _facts(data, found):
    """Items: each one rests on something the file carries, and the tree and the catalog show only items the file has."""
    items, outline = data.get('items', {}), data.get('outline', {})
    for key, item in items.items():
        if not item.get('sources') and not item.get('own'):
            found.problems.append(f'item {key}: no source row, and not marked as the author\'s own')
        for row in item.get('sources', []):
            if row['id'] not in data.get('sources', {}):
                found.problems.append(f'item {key}: source {row["id"]} is not in the file')
        for other in filter(None, [item.get('parent'), *item.get('related', [])]):
            if other not in items:
                found.problems.append(f'item {key}: names the item {other}, which is not in the file')
    for node in (outline.get('treemap') or {}).get('tree', {}).get('nodes', []):
        if node['id'] not in items or not node.get('w', 0) > 0:
            found.problems.append(f'tree: the node {node["id"]} is not an item of the file, or carries no measured width')
    for tab in (outline.get('catalog') or {}).get('tabs', []):
        for key in [tab['id'], *(row for row, _ in tab['rows'])]:
            if key not in items:
                found.problems.append(f'catalog: the item {key} of the tab {tab["id"]} is not in the file')


def _integrity(data, found):
    frames, screens = data.get('frames', {}), {s['id']: s for s in data.get('screens', [])}
    for key, svg in frames.items():
        if hashlib.sha256(svg.encode('utf-8')).hexdigest()[:16] != key:
            found.problems.append(f'frame {key}: content does not match its hash')
        if ACTIVE_SVG.search(svg):
            found.problems.append(f'frame {key}: carries a script, a link or an embedded image')
        if 'textLength' not in svg:
            found.problems.append(f'frame {key}: text runs carry no measured length')
    for sid, screen in screens.items():
        if any(shown.get('frame') not in frames or shown.get('full', shown)['frame'] not in frames for shown in (screen, *screen.get('pair', []))):
            found.problems.append(f'screen {sid}: its frame is not in the file')
        for element in screen.get('elements', []):
            if element['ref'] not in data.get('refs', {}):
                found.problems.append(f'screen {sid}: element {element["n"]} has no note')
        for link in screen.get('links', []):
            if link['target'] not in screens:
                found.problems.append(f'screen {sid}: link "{link["label"]}" leads to a screen that is not in the file')
    for key, ref in data.get('refs', {}).items():
        for row in ref.get('sources', []):
            if row['id'] not in data.get('sources', {}):
                found.problems.append(f'note {key}: source {row["id"]} is not in the file')
    for sid, source in data.get('sources', {}).items():
        if set(source) - {'title', 'type'}:
            found.problems.append(f'source {sid}: carries more than its title and type')
    listed = [shown for group in data.get('outline', {}).get('screens', {}).get('groups', []) for board in group['boards']
              for shown in (board['screen'], *(cell['screen'] for cell in board.get('row', [])))]
    listed += data.get('outline', {}).get('board', {}).get('screens', [])
    for sid in listed:
        if sid not in screens:
            found.problems.append(f'outline: screen {sid} is not in the file')
    _facts(data, found)
    site = data.get('outline', {}).get('sitemap') or {}
    for node in site.get('tree', {}).get('nodes', []):
        about = site['nodes'].get(node['id'])
        if about is None or not node.get('w', 0) > 0 or about['screen'] and about['screen'] not in screens:
            found.problems.append(f'site map: the node {node["id"]} is not described in the file, carries no measured width, or names a screen that is not in the file')
    for diagram in (data.get('outline', {}).get('flow') or {}).get('diagrams', []):
        name, boxes = diagram['id'], {node['id'] for node in diagram['nodes']}
        if ACTIVE_SVG.search(diagram['overlay']) or 'textLength' not in diagram['overlay']:
            found.problems.append(f'diagram {name}: its drawing carries a script, a link or an image, or text with no measured length')
        for holder in (*diagram['nodes'], *diagram['edges']):
            what = f'box {holder["id"]}' if 'id' in holder else f'arrow {holder["from"]} to {holder["to"]}'
            if 'id' not in holder and not {holder['from'], holder['to']} <= boxes:
                found.problems.append(f'diagram {name}: the {what} joins a box that is not in the file')
            for row in holder['sources']:
                if row['id'] not in data.get('sources', {}):
                    found.problems.append(f'diagram {name}: the {what} cites source {row["id"]}, which is not in the file')
            if data.get('project', {}).get('data') == 'factual' and not holder['sources'] and not holder['own']:
                found.problems.append(f'diagram {name}: the {what} has no source row, and is not marked as the author\'s own')
    flows = data.get('outline', {}).get('wireflow', {}).get('maps', [])
    for flow in flows:
        if ACTIVE_SVG.search(flow['overlay']) or 'textLength' not in flow['overlay']:
            found.problems.append(f'map {flow["id"]}: its drawing carries a script, a link or an image, or text with no measured length')
        named = [node['screen'] for node in flow['nodes']] + [edge[end] for edge in flow['edges'] for end in ('from', 'to') if end in edge]
        for sid in sorted(set(named) - set(screens)):
            found.problems.append(f'map {flow["id"]}: screen {sid} is not in the file')
        for edge in flow['edges']:
            if 'stub' in edge and edge['stub']['map'] not in {other['id'] for other in flows}:
                found.problems.append(f'map {flow["id"]}: a stub leads to the map {edge["stub"]["map"]}, which is not in the file')
    for scenario in data.get('outline', {}).get('walkthrough', {}).get('scenarios', []):
        steps = scenario['steps']
        for step, after in zip(steps, steps[1:] + [None]):
            links = {link['label']: link['target'] for link in screens.get(step['screen'], {}).get('links', [])}
            if step['screen'] not in screens:
                found.problems.append(f'scenario {scenario["id"]}: screen {step["screen"]} is not in the file')
            elif after and links.get(step['link']) != after['screen']:
                found.problems.append(f'scenario {scenario["id"]}: no link "{step["link"]}" leads from {step["screen"]} '
                                      f'to {after["screen"]}')
