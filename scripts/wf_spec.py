"""Project sources: load and validate them, then resolve a screen into a concrete tree.

Specs are JSON data and nothing in them is executed. Resolving a screen applies, in
order: the screen it derives from and its patch, world overrides, then `each` expansion,
fragments and `{{…}}` lookups, then the vocabulary check on the result.
"""
import copy
import json
import pathlib
import re

import wf_items
import wf_nodes
from wf_canvas import ICONS
from wf_checks import SLUG, Problem, check_basis, filled, quote
from wf_tokens import ASSETS, DEFAULT_PROFILE, PROFILES

MODES = ('page', 'view', 'state', 'sheet', 'dialog')
SURFACES = ('sheet', 'dialog')          # modes drawn over the dimmed screen they open from
REF_KINDS = ('navigation', 'action', 'control', 'data', 'structure')
SOURCE_TYPES = ('observed', 'documented', 'contract')
# Generic patterns a ref may claim without a source. The list is closed on purpose.
CONVENTIONS = ('back-link', 'close', 'cancel', 'sheet-header', 'dimmed-backdrop', 'pagination', 'search-field')
LOCALES = tuple(sorted(p.stem for p in (ASSETS / 'locale').glob('*.json')))
FORMATS = json.loads((ASSETS / 'formats.json').read_text(encoding='utf-8'))

MOMENT_KEYS = {'scroll', 'keyboard', 'overlay'}      # what one moment of a screen adds; a state may set them too
FULL_KEYS = {'id', 'title', 'mode', 'purpose', 'zones', 'links', 'content', 'hide', 'base', 'world', 'canvas', 'on', 'nav', 'draft'} | MOMENT_KEYS
DERIVED_KEYS = {'id', 'title', 'mode', 'purpose', 'state_of', 'patch', 'hide', 'world', 'base', 'canvas', 'on'} | MOMENT_KEYS
ZONE_KEYS = {'key', 'rect', 'h', 'title', 'why', 'edge', 'fill', 'pad', 'align'}
LINK_KEYS = {'label', 'target', 'zone', 'condition', 'gesture', 'alt', 'no_alt', 'transition', 'on'}
GESTURES = ('tap', 'long-press', 'swipe-left', 'swipe-right', 'swipe-up', 'swipe-down', 'auto')
UNTOUCHED = ('tap', 'auto')             # gestures that need no alternative: a tap is the plain way, auto touches nothing
WRITTEN_TRANSITIONS = ('replace', 'external')       # every other transition follows from the two screens
TAB_KEYS = {'key', 'label', 'icon', 'root', 'ref'}
TABS = (2, 5)                           # fewest and most tabs a tab bar holds
ENTRY_KEYS = {'key', 'kind', 'target', 'text', 'back'}
ENTRY_KINDS = ('launch', 'notification', 'link')      # how an app is entered: opened, from a notification, from a link
KEYBOARD_KEYS = {'type', 'return', 'ref', 'links'}
EDGES = ('top', 'bottom', 'left', 'right')
PATCH_OPS = ('set', 'replace', 'remove', 'after', 'before', 'zone')
_TEMPLATE = re.compile(r'\{\{([^{}]*)\}\}')
_COUNT = re.compile(r'count\((.*)\)$')


class Project:
    def __init__(self, folder):
        self.folder = pathlib.Path(folder)
        self.name = self.folder.name
        self.meta, self.world, self.refs, self.sources = {}, {}, {}, {}
        self.fragments, self.scenarios, self.rules = {}, {}, {}      # the optional files
        self.items = {}           # what the fact formats show; checked by wf_items
        self.flows = {}           # the diagrams of the flow format; checked by wf_diagram
        self.screens = {}
        self.problems = []
        self.canvases = [DEFAULT_PROFILE]       # the canvases every screen is drawn on: more than one pairs platforms
        self.canvas = DEFAULT_PROFILE           # the one being built: what is marked "on" another is left out of it

    def bad(self, where, subject, detail, fix, kind='spec'):
        self.problems.append(Problem(kind, where, subject, detail, fix))


# ---- loading -----------------------------------------------------------------
def load(folder):
    """Read <folder>/src. Problems are collected on the project, never raised."""
    project = Project(folder)
    src = project.folder / 'src'
    project.meta = _read(project, src / 'project.json', required=True)
    project.world = _read(project, src / 'world.json')
    project.refs = _read(project, src / 'refs.json')
    project.sources = _read(project, src / 'sources.json')
    project.fragments = _read(project, src / 'fragments.json')
    project.scenarios = _read(project, src / 'scenarios.json')      # checked by wf_scenarios
    project.rules = _read(project, src / 'rules.json')              # checked by wf_rules
    project.flows = _read(project, src / 'flows.json')
    project.items, unread = wf_items.read(src / 'items.json')
    project.problems += unread
    files = {}
    for path in sorted((src / 'screens').glob('*.json')):
        spec = _read(project, path, required=True)
        sid = spec.get('id')
        if sid in files:
            project.bad(sid, 'id', f'declared by {files[sid]} and by {path.name}', None, 'duplicate_id')
        elif sid != path.stem:
            project.bad(path.name, 'id', f'{sid!r} differs from the file name', f'set "id" to {quote(path.stem)}')
        else:
            project.screens[sid] = spec
        files.setdefault(sid, path.name)
    reads = {FORMATS[name].get('reads') for name in project.meta.get('formats') or [] if isinstance(name, str) and name in FORMATS}
    if not project.screens and (not reads or reads - {'items', 'flows'}):       # a document of facts or of diagrams alone draws no frame
        project.bad('screens', 'folder', 'no screen spec found', 'add src/screens/<id>.json')
    if 'flows' in reads and not project.flows and not any(problem.screen == 'flows.json' for problem in project.problems):
        project.bad('flows.json', 'file', 'missing or empty', 'write the diagrams the document shows: {"<id>": {"title": …, "lanes": […], "nodes": {…}, "edges": […]}}')
    if 'items' in reads and not project.items and not unread:
        project.bad('items.json', 'file', 'missing or empty', 'write the items the document shows: {"<id>": {"label": …, "what": …}}')
    _check_meta(project)
    _check_refs(project)
    _check_fragments(project)
    for sid, spec in project.screens.items():
        _check_screen(project, sid, spec)
    for i, tab in enumerate((project.meta.get('app') or {}).get('tabs') or []):
        if tab['root'] in project.screens and only(project, tab['root']):
            project.bad('project.json', f'app.tabs[{i}]', f'root {tab["root"]!r} exists on {only(project, tab["root"])} only',
                        'name a screen that every canvas draws: the tabs are one list for the whole app')
    return project


def _read(project, path, required=False):
    if not path.is_file():
        if required:
            project.bad(path.name, 'file', 'missing', f'create src/{path.name}')
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        project.bad(path.name, 'file', f'not valid JSON at line {error.lineno}, column {error.colno}: {error.msg}',
                    'fix the syntax')
        return {}
    if not isinstance(data, dict):
        project.bad(path.name, 'file', 'the top level is not an object', 'wrap the content in { }')
        return {}
    return data


def _check_meta(project):
    meta, bad = project.meta, lambda *a: project.bad('project.json', *a)
    if not filled(meta.get('title')):
        bad('title', 'missing', 'name the document')
    if meta.get('locale') not in LOCALES:
        bad('locale', f'{meta.get("locale")!r}', f'use one of {list(LOCALES)}')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(meta.get('date', ''))):
        bad('date', f'{meta.get("date")!r}', 'write the document date as YYYY-MM-DD; no clock time is read')
    if meta.get('data') not in ('fictional', 'factual'):
        bad('data', f'{meta.get("data")!r}', 'use "fictional" or "factual"')
    formats = meta.get('formats')
    if not isinstance(formats, list) or not formats or any(f not in FORMATS for f in formats):
        bad('formats', f'{formats!r}', f'list one or more of {sorted(FORMATS)}')
    wanted = meta.get('canvas', DEFAULT_PROFILE)
    names = wanted if isinstance(wanted, list) else [wanted]
    if not all(isinstance(name, str) and name in PROFILES for name in names) or len(set(names)) != len(names) \
            or isinstance(wanted, list) and len(names) < 2:
        bad('canvas', f'{meta["canvas"]!r}', f'use one of {sorted(PROFILES)}, or leave it out for {DEFAULT_PROFILE}; '
            'a list of two or more draws every screen once on each')
        names = [DEFAULT_PROFILE]
    project.canvases, project.canvas = list(names), names[0]
    turn = meta.get('orientation')
    if turn is not None and not (isinstance(turn, dict) and turn.get('value') == 'portrait' and filled(turn.get('why'))):
        bad('orientation', f'{turn!r}', 'write {"value": "portrait", "why": "<why the other orientation is left out>"}; '
            'frames are drawn upright only')
        del meta['orientation']
    _check_app(project, bad)
    if not isinstance(meta.get('outline'), dict):
        bad('outline', 'missing', 'add the outline of each format in use; see its format reference')


def _check_app(project, bad):
    """The navigation model: the tabs of the app in bar order, and the ways into it."""
    app = project.meta.get('app')
    if app is None:
        return
    if not isinstance(app, dict) or not app or set(app) - {'tabs', 'entries'}:
        bad('app', 'not {"tabs": […], "entries": […]}', 'list the tabs of the app, the ways into it, or both')
        project.meta['app'] = {}
        return
    _check_entries(project, app, bad)
    if 'tabs' not in app:
        return
    tabs = app['tabs']
    if not isinstance(tabs, list) or not TABS[0] <= len(tabs) <= TABS[1]:
        bad('app', f'{len(tabs)} tabs' if isinstance(tabs, list) else 'not {"tabs": […]}',
            f'list {TABS[0]} to {TABS[1]} tabs as {{"key", "label", "icon", "root"}}, in bar order')
        app['tabs'] = []
        return
    seen = set()
    for i, tab in enumerate(list(tabs)):
        where = f'app.tabs[{i}]'
        if not isinstance(tab, dict) or set(tab) - TAB_KEYS or not all(filled(tab.get(k)) for k in ('key', 'label', 'icon', 'root')):
            bad(where, 'needs "key", "label", "icon" and "root"', f'a tab takes {sorted(TAB_KEYS)}')
            tabs.remove(tab)
            continue
        if not SLUG.match(tab['key']) or tab['key'] in seen:
            bad(where, f'key {tab["key"]!r} is not a unique slug', 'use lower-case letters, digits and hyphens')
        if tab['icon'] not in ICONS:
            bad(where, f'icon {tab["icon"]!r} is not a glyph', f'use one of {", ".join(sorted(ICONS))}')
            tab['icon'] = 'more'
        if tab['root'] not in project.screens:
            bad(where, f'root {tab["root"]!r} is not a screen', f'use one of {", ".join(sorted(project.screens))}')
        seen.add(tab['key'])


def _check_entries(project, app, bad):
    """The ways into the app. Whether an entry names the screen that back returns to is a
    question of paths, so wf_checks asks it."""
    entries = app.get('entries')
    if entries is None:
        return
    if not isinstance(entries, list) or not entries:
        bad('app.entries', 'not a list of entries', 'write [{"key": "launch", "kind": "launch", "target": "<screen id>"}]')
        app['entries'] = []
        return
    seen = set()
    for i, entry in enumerate(list(entries)):
        where = f'app.entries[{i}]'
        if not isinstance(entry, dict) or set(entry) - ENTRY_KEYS or not all(filled(entry.get(k)) for k in ('key', 'kind', 'target')):
            bad(where, 'needs "key", "kind" and "target"', f'an entry takes {sorted(ENTRY_KEYS)}')
            entries.remove(entry)
            continue
        problems = len(project.problems)
        if not SLUG.match(entry['key']) or entry['key'] in seen:
            bad(where, f'key {entry["key"]!r} is not a unique slug', 'use lower-case letters, digits and hyphens')
        if entry['kind'] not in ENTRY_KINDS:
            bad(where, f'kind {entry["kind"]!r}', f'use one of {list(ENTRY_KINDS)}')
        for field in ('target', 'back'):
            if entry.get(field) is not None and entry[field] not in project.screens:
                bad(where, f'{field} {entry[field]!r} is not a screen', f'use one of {", ".join(sorted(project.screens))}')
        if entry.get('text') is not None and not filled(entry['text']):
            bad(where, '"text" is not text', 'write the wording of the notification or the path of the link, or leave it out')
        seen.add(entry['key'])
        if len(project.problems) > problems:
            entries.remove(entry)


def entries(project, here=True):
    """The declared ways into the app, in the order written; None when the project declares
    none. An entry follows the screen it opens: with `here`, one whose screen is left out of
    the canvas being built is left out with it."""
    app = project.meta.get('app')
    listed = app.get('entries') if isinstance(app, dict) else None
    if listed is None or not here:
        return listed
    return [entry for entry in listed if only(project, entry['target']) in (None, project.canvas)]


def _check_refs(project):
    for sid, source in project.sources.items():
        if not isinstance(source, dict) or not filled(source.get('title')) or source.get('type') not in SOURCE_TYPES:
            project.bad('sources.json', f'source {quote(sid)}', 'needs "title" and "type"',
                        f'type is one of {list(SOURCE_TYPES)}')
    for key, ref in project.refs.items():
        where = f'ref {quote(key)}'
        if not isinstance(ref, dict):
            project.bad('refs.json', where, 'not an object', 'write {"label": …, "kind": …, "purpose": …}')
            project.refs[key] = ref = {}
        for field in ('label', 'purpose'):
            if not filled(ref.get(field)):
                project.bad('refs.json', where, f'"{field}" is missing', f'write the {field}')
                ref[field] = ''
        if ref.get('kind') not in REF_KINDS:
            project.bad('refs.json', where, f'kind {ref.get("kind")!r}', f'use one of {list(REF_KINDS)}')
        if ref.get('convention') is not None and ref['convention'] not in CONVENTIONS:
            project.bad('refs.json', where, f'convention {ref["convention"]!r}',
                        f'use one of {list(CONVENTIONS)}, or drop it: anything else is own design')
        if not _strings(ref.setdefault('own', [])):
            project.bad('refs.json', where, '"own" is not a list of texts', 'list the designer\'s own decisions')
            ref['own'] = []
        rows = ref.setdefault('sources', [])
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            project.bad('refs.json', where, '"sources" is not a list of rows', 'write [{"id": …, "supports": …, "limit": …}]')
            ref['sources'] = rows = []
        check_basis(lambda detail, fix, kind, where=where: project.bad('refs.json', where, detail, fix, kind), rows, project.sources)


def _check_fragments(project):
    """A fragment is a node or a list of nodes. One that fails is emptied, so the screens
    that use it still build and the complaint is made once."""
    for name, body in project.fragments.items():
        nodes = body if isinstance(body, list) else [body]
        if not nodes or not all(isinstance(node, dict) for node in nodes):
            project.bad('fragments.json', f'fragment {quote(name)}', 'not a node or a list of nodes',
                        'write {"<component>": …} or a list of them')
        elif any('use' in node for node in _walk(body)):
            project.bad('fragments.json', f'fragment {quote(name)}', 'uses another fragment',
                        'fragments do not nest: write those nodes here')
        else:
            continue
        project.fragments[name] = []


def _strings(value):
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def _check_screen(project, sid, spec):
    def bad(subject, detail, fix, kind='spec'):
        project.bad(sid, subject, detail, fix, kind)

    mode = spec.get('mode')
    if mode not in MODES:
        bad('mode', f'{mode!r}', f'use one of {list(MODES)}')
    for field in ('title', 'purpose'):
        if not filled(spec.get(field)):
            bad(field, 'missing', f'write the screen\'s {field}')
    derived = 'state_of' in spec
    for key in sorted(set(spec) - (DERIVED_KEYS if derived else FULL_KEYS)):
        bad(f'"{key}"', 'not a property of a derived screen' if derived else 'unknown property',
            f'a screen with "state_of" takes {sorted(DERIVED_KEYS)}' if derived else f'use one of {sorted(FULL_KEYS)}')
    if not isinstance(spec.get('hide', {}), dict) or not all(filled(v) or v is None and derived for v in spec.get('hide', {}).values()):
        bad('hide', 'not a map of link label to reason', 'write {"<label>": "<why it is absent here>"}' +
            ('; null draws again a link the base hides' if derived else ''))
        spec['hide'] = {}
    if not isinstance(spec.get('world', {}), dict):
        bad('world', 'not a map of path to value', 'write {"<path>": <value>}')
        spec['world'] = {}
    if spec.get('draft') is not None and not filled(spec['draft']):
        bad('draft', 'not text', 'say in one line why the screen is not wired in yet, or remove the key')
        del spec['draft']
    _check_canvas(project, spec, mode, derived, bad)
    if spec.get('on') is not None and spec['on'] not in PROFILES:
        bad('on', f'{spec["on"]!r}', f'name the one canvas the screen exists on: {", ".join(sorted(PROFILES))}')
        del spec['on']
    profile = canvas_of(project, sid)
    _check_moment(spec, profile, bad)
    if derived:
        _check_derived(project, sid, spec, bad)
        return
    if mode == 'state':
        bad('state_of', 'missing', 'a state names the screen it is a state of')
    if mode in SURFACES and spec.get('base') not in project.screens:
        bad('base', f'{spec.get("base")!r} is not a screen', None, 'sheet_without_base')
    elif mode in SURFACES and _root(project, spec['base']).get('mode') in SURFACES:
        bad('base', f'{spec["base"]!r} is itself drawn over another screen', 'open it over the page: one surface is drawn over a page')
    if mode not in SURFACES and 'base' in spec:
        bad('base', 'only a sheet or a dialog has a base', 'remove it, or set "mode" to "sheet" or "dialog"')
    _check_nav(project, sid, spec, bad)
    keys = _check_zones(spec, bad, profile, mode)
    content = spec.get('content')
    if not isinstance(content, dict):
        bad('content', 'missing', 'map each zone key to its components')
        spec['content'] = {}
    for key in sorted(set(spec['content']) - keys):
        bad(f'content {quote(key)}', 'no zone has this key', f'use one of {sorted(keys)}')
        del spec['content'][key]
    links = spec.setdefault('links', [])
    seen = set()
    if not isinstance(links, list):
        bad('links', 'not a list', 'write [{"label": …, "target": …}]')
        spec['links'] = links = []
    for i, link in enumerate(links):
        if not isinstance(link, dict) or not filled(link.get('label')) or not filled(link.get('target')):
            bad(f'links[{i}]', 'needs "label" and "target"', 'name the action and the screen it leads to')
            links[i] = {'label': f'links[{i}]', 'target': sid}
        elif link['label'] in seen:
            bad(f'link {quote(link["label"])}', 'declared twice', 'give each link its own label')
        elif link.get('zone') is not None and link['zone'] not in keys:
            bad(f'link {quote(link["label"])}', f'zone {link["zone"]!r} is not a zone', f'use one of {sorted(keys)}')
        else:
            _check_link(link, profile, lambda detail, fix, label=link['label']: bad(f'link {quote(label)}', detail, fix))
            if link.get('on') is not None and link['on'] not in PROFILES:
                bad(f'link {quote(link["label"])}', f'"on" {link["on"]!r}', f'name the one canvas the link exists on: {", ".join(sorted(PROFILES))}')
                del link['on']
        seen.add(links[i]['label'])
    _unique_names(spec['content'], bad)


def _check_canvas(project, spec, mode, derived, bad):
    """A page's own canvas: the one it is drawn on in place of the project's. A project
    drawn on several canvases draws every screen on each, so there the key says nothing;
    where a screen exists is said with "on"."""
    if 'canvas' not in spec:
        return
    paired = len(project.canvases) > 1
    if not paired and not derived and mode not in SURFACES and spec['canvas'] in PROFILES:
        return
    bad('canvas', f'{spec["canvas"]!r}', 'remove it: the project draws every screen on each of its canvases. Write "on": "<canvas>" '
        'for a screen that exists on one of them only' if paired
        else f'a {mode} is drawn on the canvas of the screen it derives from or opens over; write "on": "<canvas>" when it exists on one canvas only'
        if derived or mode in SURFACES else f'use one of {sorted(PROFILES)}')
    del spec['canvas']


def _check_link(link, profile, bad):
    """The keys of a link that say how it is performed and how the next screen arrives."""
    for key in sorted(set(link) - LINK_KEYS):
        bad(f'unknown property "{key}"', f'a link takes {sorted(LINK_KEYS)}')
        del link[key]
    gesture = link.get('gesture', 'tap')
    if gesture not in GESTURES:
        bad(f'gesture {gesture!r}', f'use one of {list(GESTURES)}')
        del link['gesture']
    elif gesture not in UNTOUCHED and not profile.touches:
        bad(f'gesture {gesture!r} on the pointer canvas {profile.name}', 'swipes and long presses need a touch canvas; '
            'use "tap", or "auto" for something that happens by itself')
        del link['gesture']
    if link.get('transition') is not None and link['transition'] not in WRITTEN_TRANSITIONS:
        bad(f'transition {link["transition"]!r}', f'leave it out: it follows from the two screens. Write only one of {list(WRITTEN_TRANSITIONS)}')
        del link['transition']
    for key in ('alt', 'no_alt', 'condition'):
        if link.get(key) is not None and not filled(link[key]):
            bad(f'"{key}" is not text', 'write it as one line, or leave it out')
            del link[key]


def _check_nav(project, sid, spec, bad):
    """Where a screen sits in the app: the tab it belongs to and the screen it was pushed from."""
    nav = spec.get('nav')
    if nav is None:
        return
    tabs = [tab['key'] for tab in (project.meta.get('app') or {}).get('tabs', [])]
    if not isinstance(nav, dict) or set(nav) - {'tab', 'parent'} or spec.get('mode') in SURFACES:
        bad('nav', f'a {spec["mode"]} opens over its base and has no place of its own' if spec.get('mode') in SURFACES
            else 'not {"tab": …, "parent": …}', 'remove it' if spec.get('mode') in SURFACES else 'name the tab the screen '
            'belongs to and, for a pushed screen, the screen it returns to')
        spec.pop('nav')
        return
    if nav.get('tab') is not None and nav['tab'] not in tabs:
        bad('nav.tab', f'{nav["tab"]!r} is not a tab of the app', f'use one of {", ".join(tabs)}' if tabs
            else 'declare the tabs under "app" in project.json')
        del nav['tab']
    if nav.get('parent') is not None and (nav['parent'] not in project.screens or nav['parent'] == sid):
        bad('nav.parent', f'{nav["parent"]!r} is not another screen', 'name the screen that back returns to')
        del nav['parent']


def _check_moment(spec, profile, bad):
    """Scroll position, keyboard and overlay: what one moment of a screen adds to it."""
    scroll = spec.get('scroll')
    if scroll not in (None, True) and not (isinstance(scroll, dict) and set(scroll) == {'to'} and filled(scroll['to'])):
        bad('scroll', f'{scroll!r}', 'write true, or {"to": "<name of the node to scroll to>"}')
        del spec['scroll']
    board = spec.get('keyboard')
    if board is not None and not (isinstance(board, dict) and {'type', 'return'} <= set(board) <= KEYBOARD_KEYS
                                  and board['type'] in profile.keyboard and filled(board['return'])):
        bad('keyboard', f'{board!r}' if profile.touches else f'the pointer canvas {profile.name} has no keyboard',
            f'write {{"type": {" | ".join(sorted(profile.keyboard))}, "return": "<the word on the return key>"}}'
            if profile.touches else 'remove it, or draw the screen on a touch canvas')
        del spec['keyboard']
    elif board is not None and (('ref' in board) != ('links' in board) or not filled(board.get('ref', 'x'))
                                or not _strings(board.get('links', []))):
        bad('keyboard', 'a return key that leads somewhere needs "ref" and "links"',
            'write "ref": "<key>", "links": ["<link label>"], or leave both out')
        del spec['keyboard']
    overlay = spec.get('overlay')
    if overlay is not None and not (isinstance(overlay, list) and all(isinstance(item, dict) and 'toast' in item for item in overlay)):
        bad('overlay', 'not a list of toasts', 'write [{"toast": "<text>", "action": {"t": …, "ref": …, "links": […]}}]')
        del spec['overlay']


def _check_zones(spec, bad, profile, mode):
    """Zones are rectangles in percent or bands stacked top to bottom, never both on one screen."""
    zones, keys = spec.get('zones'), set()
    if not isinstance(zones, list) or not zones:
        bad('zones', 'missing', 'divide the frame into zones')
        spec['zones'] = []
        return keys
    rects = [isinstance(zone, dict) and 'rect' in zone for zone in zones]
    if any(rects) and (profile.touches or mode == 'dialog'):
        bad('zones', f'"rect" on the touch canvas {profile.name}' if profile.touches else '"rect" in a dialog',
            'write the zones as bands: leave "rect" out and set "h" to "hug", "fill" or a number. ' +
            ('Bar heights differ per platform and a screen can be taller than the glass, so percentages cannot hold here'
             if profile.touches else 'A dialog is as tall as its content'))
    elif any(rects) and not all(rects):
        bad('zones', 'some zones have "rect" and some do not', 'use rectangles for every zone of the screen, or bands for every one')
    for zone in list(zones):
        key = zone.get('key') if isinstance(zone, dict) else None
        where = f'zone {quote(key)}'
        rect = zone.get('rect') if isinstance(zone, dict) else None
        numbers = isinstance(rect, list) and len(rect) == 4 and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) for v in rect)
        if not filled(key) or key in keys or not (numbers or rect is None and isinstance(zone, dict)):
            bad(where, 'needs a unique "key" and "rect": [x, y, w, h]', 'rect is in percent of the frame; a band has no rect')
            zones.remove(zone)
            continue
        keys.add(key)
        if rect is None:
            h = zone.get('h', 'hug')
            if h not in ('hug', 'fill') and wf_nodes.complaint('num', h) is not None:
                bad(where, f'h {h!r}', 'use "hug" (as tall as its content), "fill" (the room left over) or a number')
                zone['h'] = 'hug'
        else:
            x, y, w, h = rect
            if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > 100.001 or y + h > 100.001:
                bad(where, f'rect {rect} leaves the frame', 'keep x + w and y + h within 100')
            if 'h' in zone:
                bad(where, '"h" beside "rect"', 'a rectangle already has its height; remove "h"')
        for field in ('title', 'why'):
            if not filled(zone.get(field)):
                bad(where, f'"{field}" is missing', 'name the zone and say why it sits there')
                zone[field] = ''
        for extra in sorted(set(zone) - ZONE_KEYS):
            bad(where, f'unknown property "{extra}"', f'use one of {sorted(ZONE_KEYS)}')
        edges = zone.get('edge', [])
        if not all(e in EDGES for e in ([edges] if isinstance(edges, str) else edges)):
            bad(where, f'edge {edges!r}', f'use any of {list(EDGES)}')
            zone['edge'] = []
        if zone.get('fill') is not None and zone['fill'] not in ('soft', 'sel'):
            bad(where, f'fill {zone["fill"]!r}', 'use "soft" or "sel"')
            del zone['fill']
        if zone.get('align') not in (None, 'top', 'center', 'bottom'):
            bad(where, f'align {zone["align"]!r}', 'use "top", "center" or "bottom"')
            del zone['align']
        pad = zone.get('pad', 0)
        if not (wf_nodes.complaint('num', pad) is None or wf_nodes.complaint('offset', pad) is None):
            bad(where, f'pad {pad!r}', 'use a number or [vertical, horizontal]')
            del zone['pad']
    return keys


def _check_derived(project, sid, spec, bad):
    origin = _root(project, spec.get('state_of')).get('mode') if spec.get('state_of') in project.screens else None
    if 'base' in spec:      # the same sheet or dialog, opened over another screen
        if origin not in SURFACES or spec.get('mode') != origin:
            bad('base', 'only a sheet or a dialog drawn again over another screen names a base' if origin not in SURFACES
                else f'mode {spec.get("mode")!r} beside "base"', 'remove "base"' if origin not in SURFACES
                else f'set "mode" to {quote(origin)}: with its own base this is that {origin} over another screen')
            del spec['base']
        elif spec['base'] not in project.screens:
            bad('base', f'{spec["base"]!r} is not a screen', None, 'sheet_without_base')
            del spec['base']
        elif _root(project, spec['base']).get('mode') in SURFACES:
            bad('base', f'{spec["base"]!r} is itself drawn over another screen', 'open it over the page: one surface is drawn over a page')
            del spec['base']
    elif spec.get('mode') in SURFACES:
        bad('mode', f'a {spec["mode"]} cannot derive from another screen', f'write the {spec["mode"]} in full with "base", '
            'make this a state of it, or name the other "base" it opens over')
    seen, at = {sid}, spec.get('state_of')
    while at is not None:
        if at not in project.screens or at in seen:
            bad('state_of', f'{at!r} is not another screen' if at not in project.screens else 'derives from itself',
                'name the screen this one is a state or view of')
            spec['state_of'] = None
            break
        seen.add(at)
        at = project.screens[at].get('state_of')
    patch = spec.setdefault('patch', [])
    if not isinstance(patch, list):
        bad('patch', 'not a list', 'write a list of operations')
        spec['patch'] = patch = []
    for i, op in enumerate(list(patch)):
        ops = [k for k in PATCH_OPS if k in op] if isinstance(op, dict) else []
        if len(ops) != 1:
            bad(f'patch[{i}]', f'needs exactly one of {list(PATCH_OPS)}', 'see "States" in spec.md')
            patch.remove(op)


def _unique_names(content, bad):
    seen = set()
    for node in _walk(content):
        name = node.get('name')
        if name is not None and name in seen:
            bad(f'name {quote(name)}', 'used by two nodes', 'give each named node its own name')
        seen.add(name)


def _is_data(holder, key):
    """The `where` of an each and the `with` of a use hold values for an expansion. They are
    not nodes, so a "name" inside them names nothing on the screen."""
    return isinstance(holder, dict) and ('each' in holder and key == 'where' or 'use' in holder and key == 'with')


def _walk(value):
    """Every object in a spec tree, parents first."""
    if isinstance(value, dict):
        yield value
        for key, child in value.items():
            if not _is_data(value, key):
                yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


# ---- derivation: states and views as patches -----------------------------------
def _derive(project, sid, report):
    """The full spec a screen stands for, with the patches of its chain applied."""
    spec = project.screens[sid]
    if spec.get('state_of') is None:
        return copy.deepcopy(spec)
    full = _derive(project, spec['state_of'], report)
    for i, op in enumerate(spec.get('patch', [])):
        _apply(full, op, f'patch[{i}]', report)
    full.update({k: spec[k] for k in ('id', 'title', 'mode', 'purpose', 'base', *MOMENT_KEYS) if k in spec})
    full['state_of'] = spec['state_of']
    hide = {**full.get('hide', {}), **spec.get('hide', {})}
    full['hide'] = {label: reason for label, reason in hide.items() if reason is not None}      # null: drawn again here
    full['world'] = {**full.get('world', {}), **spec.get('world', {})}
    return full


def _apply(screen, op, where, report):
    content = screen['content']
    if 'zone' in op:
        if op['zone'] in {zone['key'] for zone in screen['zones']}:
            content[op['zone']] = copy.deepcopy(op.get('content', []))
        else:
            report('spec', where, f'{quote(op["zone"])} is not a zone of the screen it derives from',
                   'use a zone key of the base screen')
        return
    kind = next(k for k in PATCH_OPS if k in op)
    target = _find(content, op[kind])
    if target is None:
        report('spec', where, f'no node is named {quote(op[kind])} in the screen it derives from',
               'set "name" on the node in the base screen')
        return
    holder, key = target
    if kind == 'set':
        for prop, value in op.get('props', {}).items():
            if value is None:
                holder[key].pop(prop, None)
            else:
                holder[key][prop] = copy.deepcopy(value)
    elif kind == 'replace':
        holder[key] = copy.deepcopy(op.get('with'))
    elif not isinstance(holder, list):
        if kind == 'remove':
            del holder[key]
        else:
            report('spec', where, f'{quote(op[kind])} is a zone\'s only node, so nothing can go beside it',
                   'wrap the zone content in a list')
    elif kind == 'remove':
        del holder[key]
    else:
        added = copy.deepcopy(op.get('add'))
        holder[key + (kind == 'after'):key + (kind == 'after')] = added if isinstance(added, list) else [added]


def _find(tree, name):
    """The container and key of the node called `name`."""
    items = tree.items() if isinstance(tree, dict) else enumerate(tree) if isinstance(tree, list) else ()
    for key, value in items:
        if _is_data(tree, key):
            continue
        if isinstance(value, dict) and value.get('name') == name:
            return tree, key
        found = _find(value, name)
        if found:
            return found
    return None


# ---- families: a screen with its states and views, and the surface over a page ---------
def _root(project, sid):
    """The spec a state or a view derives from, through every step of its chain. A sheet or
    a dialog drawn again over another base is a place of its own, so the chain stops there."""
    seen = set()
    while sid in project.screens and sid not in seen and project.screens[sid].get('state_of') in project.screens \
            and project.screens[sid].get('base') not in project.screens:
        seen.add(sid)
        sid = project.screens[sid]['state_of']
    return project.screens.get(sid, {})


def family(project, sid):
    """The id of the screen that `sid` is, or is a state or a view of."""
    return _root(project, sid).get('id', sid)


def place(project, sid):
    """Where a screen sits: (surface, base, tab, parent). A sheet or a dialog sits in the tab of its base."""
    root = _root(project, sid)
    surface = root.get('mode') if root.get('mode') in SURFACES else 'page'
    base = root.get('base') if surface != 'page' and root.get('base') in project.screens else None
    nav = (_root(project, base) if base else root).get('nav') or {}
    return surface, base, nav.get('tab'), None if base else nav.get('parent')


def transition(project, sid, link):
    """How the target of a link arrives. A link writes it only when it replaces the screen
    for good or leaves the app; everything else follows from the two screens."""
    if link.get('transition'):
        return link['transition']
    target = link['target']
    if target not in project.screens:
        return 'push'
    _, base, tab, parent = place(project, sid)
    there, _, there_tab, _ = place(project, target)
    home = family(project, target)
    if home == family(project, sid):
        return 'none'
    if there != 'page':
        return 'modal'
    if home in _behind(project, sid):
        return 'back'
    roots = {t['root'] for t in (project.meta.get('app') or {}).get('tabs', [])}
    if home in roots and there_tab != tab:
        return 'tab'
    return 'push'


def _behind(project, sid):
    """The screens a screen lies over: the one it opens over or was pushed from, and so on down."""
    out = []
    while sid in project.screens:
        _, base, _, parent = place(project, sid)
        sid = base or parent
        if sid is None or family(project, sid) in out:
            break
        out.append(family(project, sid))
    return out


def _app(project, sid, screen, expand, data):
    """What a navbar and a tabbar draw without being told: the title to go back to, the
    tabs with the selected one, and the declared links that switch to each tab. A link to a
    state of the tab the screen is in is not the tab item's: something on the page performs it."""
    _, _, tab, parent = place(project, sid)
    tabs = (project.meta.get('app') or {}).get('tabs', [])
    back = expand(_root(project, parent).get('title', ''), data) if parent else None
    reach = {t['key']: [link['label'] for link in screen.get('links', [])
                        if link['target'] in project.screens and family(project, link['target']) == t['root']
                        and transition(project, sid, link) == 'tab'] for t in tabs}
    return dict(back=back, tabs=tabs, tab=tab, tab_links=reach)


# ---- expressions ---------------------------------------------------------------
class _Unresolved(Exception):
    """A path that leads nowhere. `root` is its first name when even that is unknown."""

    def __init__(self, detail, root=None):
        super().__init__(detail)
        self.root = root


def _lookup(path, scope):
    node = scope
    for i, part in enumerate(path.strip().split('.')):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            raise _Unresolved(f'{path.strip()!r}: no {part!r}', None if i else part)
    return node


def _plain(value):
    """How a value reads inside text, and how count() and where compare."""
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return '' if value is None else str(value)


def _evaluate(expression, scope):
    expression = expression.strip()
    call = _COUNT.match(expression)
    if not call:
        return _lookup(expression, scope)
    collection, *conditions = [part.strip() for part in call.group(1).split(',')]
    rows = _lookup(collection, scope)
    if not isinstance(rows, list):
        raise _Unresolved(f'{collection!r} is not a list')
    tests = []
    for condition in conditions:
        key, equals, value = condition.partition('=')
        if not equals:
            raise _Unresolved(f'count() condition {condition!r} is not key=value')
        value = value.strip()
        tests.append((key.strip(), _plain(_lookup(value[1:], scope)) if value.startswith('$') else value))
    return sum(1 for row in rows if isinstance(row, dict) and all(_plain(row.get(k)) == v for k, v in tests))


class _Expand:
    """Evaluate `{{…}}` in every string, splice `each` items and fragments into their lists.

    A fragment reads the world and the names its `use` binds, nothing else of the place it
    is used in, so the same fragment means the same thing on every screen.
    """

    def __init__(self, world, fragments, report):
        self.world, self.fragments, self.report = world, fragments, report
        self.inside = None      # the fragment being expanded

    def _unresolved(self, subject, error):
        if self.inside and error.root:
            self.report('spec', f'use {quote(self.inside)}', f'the fragment reads {subject} and nothing binds '
                        f'{quote(error.root)}', f'add {quote(error.root)} under "with", or add the path to world.json')
        else:
            where = f'use {quote(self.inside)} › ' if self.inside else ''
            self.report('unresolved_world_ref', where + subject, str(error))

    def _value(self, expression, scope):
        try:
            return _evaluate(expression, scope)
        except _Unresolved as error:
            self._unresolved(f'expression {{{{{expression.strip()}}}}}', error)
            return ''

    def __call__(self, value, scope):
        if isinstance(value, str):
            whole = _TEMPLATE.fullmatch(value)
            if whole:
                return self._value(whole.group(1), scope)       # keeps the value's type: a number, a flag, a list
            return _TEMPLATE.sub(lambda m: _plain(self._value(m.group(1), scope)), value)
        if isinstance(value, list):
            out = []
            for item in value:
                if isinstance(item, dict) and 'each' in item:
                    out += self._each(item, scope)
                elif isinstance(item, dict) and 'use' in item:
                    part = self._use(item, scope)
                    out += part if isinstance(part, list) else [part]
                else:
                    out.append(self(item, scope))
            return out
        if isinstance(value, dict):
            if 'each' in value:
                self.report('spec', '"each"', 'used where a single value is expected', 'put the each object inside a list')
                return None
            if 'use' in value:
                return self._use(value, scope)
            return {key: self(child, scope) for key, child in value.items()}
        return value

    def _each(self, item, scope):
        for key in sorted(set(item) - {'each', 'as', 'where', 'do'}):
            self.report('spec', '"each"', f'unknown property "{key}"', 'an each object takes "each", "as", "where" and "do"')
        try:
            rows = _lookup(str(item['each']), scope)
        except _Unresolved as error:
            self._unresolved(f'each {quote(item["each"])}', error)
            return []
        if not isinstance(rows, list) or 'do' not in item:
            self.report('spec', f'each {quote(item["each"])}', 'needs a list to walk and a "do" template',
                        'point "each" at a collection in world.json')
            return []
        where = self(item.get('where', {}), scope)
        name = item.get('as', 'it')
        return [self(item['do'], {**scope, name: row}) for row in rows
                if all(isinstance(row, dict) and _plain(row.get(k)) == _plain(v) for k, v in where.items())]

    def _use(self, node, scope):
        """The nodes of a fragment, with the `with` values bound for its expressions."""
        name, bound = node['use'], node.get('with', {})
        where = f'use {quote(name)}'
        for key in sorted(set(node) - {'use', 'with'}):
            self.report('spec', where, f'unknown property "{key}"', 'a use object takes "use" and "with"')
        if not isinstance(name, str) or name not in self.fragments:
            self.report('spec', where, 'no fragment has this name',
                        f'use one of {", ".join(sorted(self.fragments)) or "none: fragments.json is empty"}, '
                        'or add it to fragments.json')
            return []
        if not isinstance(bound, dict):
            self.report('spec', where, '"with" is not an object', 'write {"<name>": <value>}')
            bound = {}
        bound = self(bound, scope)
        self.inside = name
        try:
            return self(self.fragments[name], {**self.world, **bound})
        finally:
            self.inside = None


def say(project, text, subject):
    """A text of project.json with its `{{…}}` read from the world: (text, problems)."""
    problems = []
    expand = _Expand(project.world, {}, lambda kind, where, detail, fix=None:
                     problems.append(Problem(kind, 'project.json', f'{subject} › {where}', detail, fix)))
    return _plain(expand(text, project.world)), problems


def _override(world, path, value):
    node, *rest = world, *path.split('.')
    for part in rest[:-1]:
        node = node[int(part)] if isinstance(node, list) else node.setdefault(part, {})
    if isinstance(node, list):
        node[int(rest[-1])] = value
    else:
        node[rest[-1]] = value


# ---- resolving -----------------------------------------------------------------
def canvas_of(project, sid, seen=()):
    """The canvas profile a screen is drawn on: that of the screen it derives from or opens
    over, else its own, else the project's."""
    spec = project.screens[sid]
    parent = spec['base'] if spec.get('base') in project.screens else spec.get('state_of') or spec.get('base')
    if parent in project.screens and parent not in seen and parent != sid:
        return canvas_of(project, parent, (*seen, sid))
    name = spec.get('canvas') or project.canvas
    return PROFILES[name if name in PROFILES else DEFAULT_PROFILE]


def only(project, sid, seen=()):
    """The one canvas a screen exists on, as its "on" says; None when it is drawn wherever
    the project is. A state, a sheet or a dialog follows the screen it stands on."""
    spec = project.screens[sid]
    if spec.get('on'):
        return spec['on']
    parent = spec['base'] if spec.get('base') in project.screens else spec.get('state_of') or spec.get('base')
    if parent in project.screens and parent not in seen and parent != sid:
        return only(project, parent, (*seen, sid))
    return None


def carried(project, sid):
    """The references a screen's spec names, read without drawing it. A build that leaves
    the screen out has no frame to find them on, and must not call them unused."""
    screen, _ = resolve(project, sid)
    return {node['ref'] for node in _walk([screen['content'], screen['overlay'], screen['keyboard']]) if isinstance(node.get('ref'), str)}


def resolve(project, sid, world=None):
    """A screen ready to lay out, and the problems met on the way.

    `world` carries the overrides of a sheet when its base is resolved for the backdrop,
    so both layers show the same moment.
    """
    problems = []

    def report(kind, subject, detail, fix=None):
        problems.append(Problem(kind, sid, subject, detail, fix))

    screen = _derive(project, sid, report)
    # a link that exists on another canvas is not declared on this one: label -> the canvas it exists on
    off = {link['label']: link['on'] for link in screen.get('links', []) if link.get('on') not in (None, project.canvas)}
    screen['links'] = [link for link in screen.get('links', []) if link['label'] not in off]
    screen['hide'] = {label: why for label, why in screen.get('hide', {}).items() if label not in off}
    screen['off'] = off
    overrides = {**screen.get('world', {}), **(world or {})}
    data = copy.deepcopy(project.world)
    for path, value in overrides.items():
        try:
            _override(data, path, value)
        except (KeyError, IndexError, ValueError, TypeError):
            report('unresolved_world_ref', f'world override {quote(path)}', 'the path does not exist in world.json')
    screen['world'] = overrides
    expand = _Expand(data, project.fragments, report)
    screen['title'] = expand(screen.get('title', ''), data)
    screen['content'] = expand(screen.get('content', {}), data)
    screen['overlay'] = expand(screen.get('overlay') or [], data)
    screen['keyboard'] = expand(screen.get('keyboard'), data)
    screen.setdefault('hide', {})
    screen.setdefault('links', [])
    screen['surface'] = place(project, sid)[0]
    screen['app'] = _app(project, sid, screen, expand, data)
    wf_nodes.check(screen, lambda where, detail, fix: report('spec', where, detail, fix), canvas_of(project, sid))
    return screen, problems

