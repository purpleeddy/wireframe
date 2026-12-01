"""Format "catalog": the items of a project as a table, a tab per group.

A tab names an item; its rows are the items under it that have nothing under them. The
columns and the filters name fields of those rows. Everything the page offers is checked
here against the rows, so no tab, column or filter value can come up empty.
"""
from wf_checks import Problem, filled, quote

NAME = 'catalog'


def read(out, raw, build):
    """The catalog as data for the shell. `out` collects complaints about the outline."""
    out.keys(raw, '', ('title', 'intro', 'tabs', 'columns', 'filters'))
    found = build.items

    def empty(path, detail, fix):
        out.problems.append(Problem('no_match', 'project.json', f'outline.{NAME}{path}', detail, fix))

    tabs = _tabs(out, raw.get('tabs'), found, empty)
    rows = [(key, found.items[key]['fields']) for tab in tabs for key, _ in tab['rows']]
    held = sorted({name for _, fields in rows for name in fields})
    known = f'use one of {", ".join(held)}' if held else 'give the rows "fields" first'
    columns = []
    for i, name in enumerate(_listed(out, raw.get('columns', []), '.columns')):
        if not filled(name) or name in columns:
            out.bad(f'.columns[{i}]', f'{name!r} is {"listed twice" if filled(name) else "not a field name"}', 'list each field once, by the name the items give it')
        elif name not in held and tabs:
            empty(f'.columns[{i}]', f'no row has a field {quote(name)}', known)
        else:
            columns.append(name)
    filters = []
    for i, entry in enumerate(_listed(out, raw.get('filters', []), '.filters')):
        path = f'.filters[{i}]'
        name, wanted = (entry.get('field'), entry.get('values')) if isinstance(entry, dict) else (entry, None)
        typed = isinstance(entry, dict) and (set(entry) - {'field', 'values'} or not isinstance(wanted, list) or not wanted
                                             or not all(filled(value) for value in wanted))
        if not filled(name) or typed or any(name == other['field'] for other in filters):
            out.bad(path, f'{entry!r} is not a field name, or names a field twice',
                    'write "<field>", or {"field": "<field>", "values": ["<value>", …]} to set the order of its values')
            continue
        have = list(dict.fromkeys(fields[name] for _, fields in rows if name in fields))        # in the order the rows give them
        if not have:
            if tabs:
                empty(path, f'no row has a field {quote(name)}', known)
            continue
        for value in wanted or ():
            if value not in have:
                empty(path, f'the value {quote(value)} of {quote(name)} fits no row', f'use the values the rows have: {", ".join(have)}')
        unlisted = [value for value in have if wanted and value not in wanted]
        if unlisted:
            holder = next(key for key, fields in rows if fields.get(name) == unlisted[0])
            empty(path, f'item {quote(holder)} has {quote(name)} {quote(unlisted[0])}, which the filter does not list',
                  'add the value to "values", or leave "values" out')
        filters.append(dict(field=name, values=[value for value in wanted if value in have] if wanted else have))
    heading = out.text(raw, 'title', '') or build.project.meta.get('title') or ''
    return dict(title=heading, intro=out.text(raw, 'intro', ''), tabs=tabs, columns=columns, filters=filters)


def _tabs(out, listed, found, empty):
    """Each tab with its rows as [item id, the groups between the tab and the row]."""
    if not isinstance(listed, list) or not listed:
        out.bad('.tabs', 'missing', 'list the id of one item or more: each is a tab, and what stands under it are its rows')
        return []
    tabs = []
    for i, key in enumerate(listed):
        path = f'.tabs[{i}]'
        if not isinstance(key, str) or key not in found.items:
            if not isinstance(key, str) or key not in found.cut:        # an item that was taken out has its own message
                out.bad(path, f'{key!r} is not an item', 'use the id of an item that others stand under')
            continue
        over = [other for other in found.above(key) if other in listed]
        if key in listed[:i] or over:
            out.bad(path, f'{quote(key)} stands under the tab {quote(over[0])}' if over else f'{quote(key)} is listed twice',
                    'a row belongs to one tab: keep one of the two')
            continue
        rows = []
        for row in found.leaves(key):
            above = list(found.above(row))
            groups = above[:above.index(key)]
            rows.append([row, ' › '.join(found.items[step]['label'] for step in reversed(groups))])
        if not rows:
            empty(path, f'the tab {quote(key)} holds no row: nothing stands under the item', 'name an item that others stand under, or take the tab out')
            continue
        tabs.append(dict(id=key, rows=rows))
    return tabs


def _listed(out, value, path):
    if not isinstance(value, list):
        out.bad(path, 'not a list', 'list field names')
        return []
    return value
