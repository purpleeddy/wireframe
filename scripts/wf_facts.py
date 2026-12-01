"""The fact table of a document, for the note that is kept beside it.

The published file drops where a source lives (`location`, `lines`); this table keeps it, so
a claim can be traced back to the lines that support it. The column of the location is
named by the configuration's evidence_label.
"""
from wf_spec import SOURCE_TYPES

LABEL = 'Location'


def location(source):
    """Where a source lives. `wiki` is the older name of the key and is still read."""
    return source.get('location', source.get('wiki'))
ELEMENTS = ('{n} elements, each reference counted once however many frames draw it. An element with '
            'sources of two types counts under both. Position, size and order are own design for every element.')
DIAGRAMS = ('{n} boxes and arrows, every one a diagram of the document draws. One with sources of two types counts under both. '
            'Where a box stands and the order of the steps are the author\'s own.')
ITEMS = ('{n} items, every one the document shows. An item with sources of two types counts under both. '
         'The grouping and the order of the items are the author\'s own.')


def _cell(value):
    return ' '.join(str('' if value is None else value).split()).replace('|', '\\|')


def _row(cells):
    return '| ' + ' | '.join(_cell(cell) for cell in cells) + ' |'


def _part(project, heading, one, many, holders, note, bases, label):
    """A table with one row per source row of each holder, then the holders counted by basis."""
    columns = ('Statement', 'Limit', 'Source', 'Type', label, 'Lines')
    lines = [f'## {heading}', '', _row((one, *columns)), _row(['---'] * (len(columns) + 1))]
    for key, holder in holders.items():
        for row in holder['sources']:
            source = project.sources.get(row.get('id'), {})
            lines.append(_row([f'{holder["label"]} (`{key}`)', row.get('supports'), row.get('limit'), source.get('title'),
                               source.get('type'), location(source), source.get('lines')]))
    counts = {basis: 0 for basis in (*bases, 'own only')}
    for holder in holders.values():
        found = {project.sources.get(row.get('id'), {}).get('type') for row in holder['sources']} & set(SOURCE_TYPES)
        found |= {'convention'} if holder.get('convention') else set()
        for basis in found or {'own only'}:
            counts[basis] += 1
    share = round(100 * counts['own only'] / len(holders)) if holders else 0
    lines += ['', f'## {many} by basis', '', note.replace('{n}', str(len(holders))), '', _row(['Basis', many]), _row(['---', '---'])]
    return lines + [_row([basis, f'{count} ({share}%)' if basis == 'own only' else count]) for basis, count in counts.items()]


def table(build, label=LABEL):
    """Markdown: the source rows of every reference a frame draws and of every item the
    document shows, each followed by a count by basis. `label` names the location column."""
    project, lines = build.project, []
    if build.frames:
        drawn = {element['ref'] for frame in build.frames for element in frame.drawn}
        used = {key: ref for key, ref in project.refs.items() if key in drawn}
        lines += _part(project, 'Facts', 'Element', 'Elements', used, ELEMENTS, (*SOURCE_TYPES, 'convention'), label)
    shown = {key: build.items.items[key] for key in build.document['items']}
    if shown:
        lines += ([''] if lines else []) + _part(project, 'Item facts', 'Item', 'Items', shown, ITEMS, SOURCE_TYPES, label)
    drawn = {}
    for diagram in (build.document['outline'].get('flow') or {}).get('diagrams', []):
        drawn.update({f'{diagram["id"]}/{node["id"]}': node for node in diagram['nodes']})
        drawn.update({f'{diagram["id"]}/{edge["from"]}>{edge["to"]}': dict(edge, label=edge['label'] or f'{edge["from"]} → {edge["to"]}') for edge in diagram['edges']})
    if drawn:
        lines += ([''] if lines else []) + _part(project, 'Diagram facts', 'Box or arrow', 'Boxes and arrows', drawn, DIAGRAMS, SOURCE_TYPES, label)
    return '\n'.join(lines) + '\n'
