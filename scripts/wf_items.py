"""Items: the facts a tree or a catalog shows, and what each one rests on.

`src/items.json` maps an id to an item: a label, what it is, the item above it, its
fields, its source rows and what in it is the author's own. Every item is a claim a
reader may take for a fact, so each one has a source row or says that it is the author's.
This module reads the file, checks every item, and answers questions about the tree the
`parent` fields form. references/spec.md gives the shape of the file.
"""
import json
import re

from wf_checks import NEW_WORDS, SLUG, Problem, check_basis, filled, matcher, quote, stiff

FILE = 'items.json'
KEYS = ('label', 'parent', 'what', 'fields', 'sources', 'own', 'related')
ROW_KEYS = ('id', 'supports', 'limit')
TYPES = ('observed', 'documented', 'contract')      # the order a basis line names them in
RESERVED = ('app', 'nav', 'note', 'note-body', 'note-title', 'positions', 'wf-data')        # ids the page uses for its own parts


def read(path):
    """The items of a project and the problems met while reading: (items, problems).
    An id written twice is reported, because JSON alone would keep the last one in silence."""
    if not path.is_file():
        return {}, []
    twice = []

    def pairs(found):
        keys = [key for key, _ in found]
        twice.append(sorted({key for key in keys if keys.count(key) > 1}))
        return dict(found)

    try:
        data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs)
    except json.JSONDecodeError as error:
        return {}, [Problem('spec', FILE, 'file', f'not valid JSON at line {error.lineno}, column {error.colno}: {error.msg}', 'fix the syntax')]
    if not isinstance(data, dict):
        return {}, [Problem('spec', FILE, 'file', 'the top level is not an object', 'write {"<id>": {"label": …, "what": …}, …}')]
    # the outermost object is finished last: its repeats are item ids
    return data, [Problem('duplicate_id', FILE, f'item {quote(key)}', 'the id is written more than once', 'give every item its own id')
                  for key in twice[-1]]


class Items:
    """The checked items of a project. `items` holds the ones that can be shown, `kids` the
    ids under each of them in the order written, `roots` the ones with nothing above."""

    def __init__(self, project):
        self.problems, self.items = [], {}
        raw = project.items
        for key, item in raw.items():
            if self._shape(key, item):
                self.items[key] = item
        self._parents(raw)
        self.kids = {key: [] for key in self.items}
        for key, item in self.items.items():
            if item.get('parent') is not None:
                self.kids[item['parent']].append(key)
        self.roots = [key for key, item in self.items.items() if item.get('parent') is None]
        for key, item in self.items.items():
            self._basis(key, item, project.sources)
            self._related(key, item, raw)

    def bad(self, key, detail, fix, kind='spec'):
        self.problems.append(Problem(kind, FILE, f'item {quote(key)}', detail, fix))

    def _shape(self, key, item):
        """Whether an entry is an item that can be read at all."""
        if not isinstance(item, dict):
            self.bad(key, 'not an object', 'write {"label": …, "what": …, "parent": …}')
            return False
        if not SLUG.match(key):
            self.bad(key, 'the id is part of links', 'use lower-case letters, digits and hyphens')
        if key in RESERVED:
            self.bad(key, 'the page uses this id for a part of its own', 'give the item another id')
        for name in sorted(set(item) - set(KEYS)):
            self.bad(key, f'unknown property "{name}"', f'use one of {list(KEYS)}')
        for name in ('label', 'what'):
            if not filled(item.get(name)):
                self.bad(key, f'"{name}" is missing', 'write the name a reader sees' if name == 'label' else 'say in a sentence or two what the item is')
                item[name] = ''
        fields = item.setdefault('fields', {})
        if not isinstance(fields, dict) or not all(filled(name) and isinstance(value, (str, int, float)) and not isinstance(value, bool)
                                                   for name, value in fields.items()):
            self.bad(key, '"fields" is not a map of names to texts or numbers', 'write {"<column head>": "<value>", …}')
            item['fields'] = {}
        item['fields'] = {name: str(value) for name, value in item['fields'].items()}
        for name in ('own', 'related'):
            listed = item.setdefault(name, [])
            if not isinstance(listed, list) or not all(filled(entry) for entry in listed):
                self.bad(key, f'"{name}" is not a list of texts', 'list what in the item is the author\'s own' if name == 'own' else 'list item ids')
                item[name] = []
        rows = item.setdefault('sources', [])
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            self.bad(key, '"sources" is not a list of rows', 'write [{"id": …, "supports": …, "limit": …}]')
            item['sources'] = []
        return True

    def _parents(self, raw):
        """Take out every item that hangs on nothing: its parent is no item, or it is its
        own ancestor. What stands under such an item goes with it, without a message of its own."""
        cut = set()
        for key, item in self.items.items():
            parent = item.get('parent')
            if parent is None:
                continue
            if not isinstance(parent, str) or parent not in raw:
                self.bad(key, f'parent {parent!r} is not an item', 'name the id of the item it stands under, or leave "parent" out for the top',
                         'unknown_parent')
                cut.add(key)
        for key in self.items:
            chain, at = [key], self.items[key].get('parent')
            while isinstance(at, str) and at in self.items and at not in chain:
                chain.append(at)
                at = self.items[at].get('parent')
            if at == key and key == min(chain):        # each ring is reported once, from its first id
                self.bad(key, f'is its own ancestor: {" → ".join(chain + [key])}', 'take one "parent" out of the ring', 'item_cycle')
            if at is not None:      # a ring, or a top that is no item: either way it hangs on nothing
                cut.add(key)
        grown = True
        while grown:                # and everything under what was cut
            under = {key for key, item in self.items.items() if item.get('parent') in cut} - cut
            grown = bool(under)
            cut |= under
        self.cut = cut
        self.items = {key: item for key, item in self.items.items() if key not in cut}

    def _basis(self, key, item, sources):
        check_basis(lambda detail, fix, kind: self.bad(key, detail, fix, kind), item['sources'], sources, ROW_KEYS, True, item['own'])

    def _related(self, key, item, raw):
        for other in item['related']:
            if other == key or other not in raw:
                self.bad(key, f'related {other!r} is {"the item itself" if other == key else "not an item"}',
                         'name the id of another item, or take the entry out', 'unknown_related')
        item['related'] = [other for other in item['related'] if other in self.items and other != key]

    # ---- the tree the parents form ---------------------------------------------
    def under(self, key):
        """Every id under an item, parents before their children, in the order written."""
        for child in self.kids.get(key, ()):
            yield child
            yield from self.under(child)

    def leaves(self, key):
        return [other for other in self.under(key) if not self.kids[other]]

    def above(self, key):
        """The ids above an item, nearest first."""
        at = self.items[key].get('parent')
        while at is not None:
            yield at
            at = self.items[at].get('parent')

    def basis(self, key, sources, words):
        return basis_line(self.items[key], sources, words)


def basis_line(holder, sources, words):
    """One line that says what an item, or a box or an arrow of a diagram, rests on: its
    sources by type, then whether part of it is the author's."""
    counts = {}
    for row in holder['sources']:
        kind = sources.get(row.get('id'), {}).get('type')
        counts[kind] = counts.get(kind, 0) + 1
    parts = [f'{words["basis"][kind]} {counts[kind]}' for kind in TYPES if counts.get(kind)]
    return ' · '.join(parts + ([words['facts']['own']] if holder['own'] else []))


def lint(items, words):
    """Text rules for what an item says about itself. `words` is the locale's lint table."""
    out, filler, stiffness = [], matcher(words['filler']), stiff(words)
    for key, item in sorted(items.items()):
        lint_holder(out, FILE, f'item {quote(key)}', item, filler, stiffness, 'say what the item is, not what it is called')
    return out


def lint_holder(out, file, where, holder, filler, stiffness, fix):
    """The text rules for one holder that says what it is (an item, a box of a diagram): its "what" and own entries
    read plainly, "what" adds words to the label, no filler. Problems are appended to `out`."""
    for part, text in [('what', holder['what'])] + [(f'own {quote(entry)}', entry) for entry in holder.get('own', [])]:
        why = stiffness(str(text))
        if why:
            out.append(Problem('stiff_text', file, f'{where} {part}', why))
    added = _content_words(holder['what']) - _content_words(holder['label'])
    if holder['what'] and len(added) < NEW_WORDS:
        out.append(Problem('purpose_restates_label', file, where, f'"what" {quote(holder["what"])} adds {len(added)} word(s) to '
                           f'label {quote(holder["label"])}, at least {NEW_WORDS} expected', fix))
    hit = filler(holder['what'])
    if hit:
        out.append(Problem('filler', file, f'{where} what', f'contains {quote(hit)}'))


def source_texts(file, where, rows):
    """The supports and limit of each source row, as (file, subject, text)."""
    for row in rows:
        for name in ('supports', 'limit'):
            yield file, f'{where} source {quote(row.get("id"))} {name}', str(row.get(name, ''))


def _content_words(text):
    return {word for word in re.findall(r'\w+', text.lower()) if len(word) > 2}


def texts(items):
    """Every text of every item, as (file, subject, text): what the rules file reads."""
    for key, item in items.items():
        where = f'item {quote(key)}'
        yield FILE, f'{where} label', item['label']
        yield FILE, f'{where} what', item['what']
        for name, value in item['fields'].items():
            yield FILE, f'{where} field {quote(name)}', f'{name} {value}'
        for entry in item['own']:
            yield FILE, f'{where} own', entry
        yield from source_texts(FILE, where, item['sources'])
