"""Format "treemap": the items of a project as one tree, from a root to its leaves.

The outline names the root and the levels. This module turns the items under the root
into the nodes of wf_tree, lays the tree out, and returns what the page kit shows. The
line at the right edge of a row is the basis of its item, so a reader sees which leaves
rest on a source without opening one.
"""
import hashlib

import wf_tree
from wf_checks import Problem, filled, quote

NAME = 'treemap'


def read(out, raw, build):
    """The tree as data for the shell, and its layout for a raster: (data, tree), or
    (None, None) when the outline names no tree. `out` collects complaints about the outline."""
    out.keys(raw, '', ('title', 'intro', 'root', 'levels'))
    found, project, words = build.items, build.project, build.strings['shell']
    root = raw.get('root')
    if root is None:
        if len(found.roots) != 1:
            out.bad('.root', f'{len(found.roots)} items have no parent' + (f': {", ".join(found.roots[:5])}' if found.roots else ''),
                    'name the item the tree starts at' if found.roots else 'write the items in items.json: the top one has no "parent"')
            return None, None
        root = found.roots[0]
    elif not isinstance(root, str) or root not in found.items:
        if not isinstance(root, str) or root not in found.cut:      # an item that was taken out has its own message
            out.bad('.root', f'{root!r} is not an item', f'use the id of an item, such as {", ".join(found.roots[:5]) or "one items.json holds"}')
        return None, None
    if not found.kids[root]:
        out.bad('.root', f'{quote(root)} has nothing under it', 'name an item that others stand under')
        return None, None
    levels = raw.get('levels')
    if not isinstance(levels, list) or not all(filled(name) for name in levels):
        out.bad('.levels', 'missing' if levels is None else 'not a list of names', 'name every level of the tree, the root\'s first')
        levels = []
    heading = out.text(raw, 'title', '') or project.meta.get('title') or ''

    def node(key):
        made = wf_tree.Node(key, found.items[key]['label'], found.basis(key, project.sources, words))
        made.children = [node(child) for child in found.kids[key]]
        return made

    def lay():
        return wf_tree.Tree(NAME, heading, node(root), levels, words['facts']['basis'], words['treemap']['folded'],
                            build.strings['caption']['facts'] if build.notice else '')

    laid = lay()
    drawing = laid.svg()
    if lay().svg() != drawing:
        out.problems.append(Problem('non_deterministic_render', 'project.json', f'outline.{NAME}', 'two layouts of the same items differ'))
    if levels and len(levels) != laid.levels:
        out.bad('.levels', f'{len(levels)} names for a tree of {laid.levels} levels', 'name every level, the root\'s first')
    for kind, key, detail, fix in laid.problems:
        out.problems.append(Problem(kind, 'items.json', f'item {quote(key)}', detail, fix))
    laid.record = dict(width=laid.w, height=laid.h, levels=laid.levels, nodes=len(laid.nodes),
                       sha256=hashlib.sha256(drawing.encode('utf-8')).hexdigest())
    return dict(title=heading, intro=out.text(raw, 'intro', ''), root=root, tree=laid.data()), laid
