"""The rules file: statements a document keeps, strings it never carries, one word per concept.

`src/rules.json` is optional. Its lists are checked against what the frames draw, what
the notes say, and what the outline and the scenarios call things. Matching ignores case and runs of whitespace (wf_checks.matcher).
references/spec.md gives the shape of the file.
"""
from wf_checks import Problem, filled, matcher, quote

FILE = 'rules.json'
KEYS = ('keep', 'forbid', 'one_word')
KEEP_KEYS = ('short', 'screens', 'full', 'ref', 'zone')


def _texts(value):
    return isinstance(value, list) and bool(value) and all(filled(v) for v in value)


def notes(project):
    """Every note text a reader can open, as (file or screen, subject, text)."""
    for key, ref in project.refs.items():
        yield 'refs.json', f'ref {quote(key)} purpose', ref['purpose']
        for item in ref['own']:
            yield 'refs.json', f'ref {quote(key)} own', item
        for row in ref['sources']:
            for field in ('supports', 'limit'):
                yield 'refs.json', f'ref {quote(key)} source {quote(row.get("id"))} {field}', str(row.get(field, ''))
    for sid, screen in project.screens.items():
        yield sid, 'purpose', str(screen.get('purpose', ''))
        for zone in screen.get('zones', []):
            yield sid, f'zone {quote(zone["key"])} why', zone['why']


OUTLINE_TEXTS = ('intro', 'title', 'note', 'caption', 'label')     # the outline keys that hold wording, not ids


def names(project):
    """The short texts around the frames: what things are called in notes, in the outline
    and in scenarios, as (file or screen, subject, text)."""
    yield 'project.json', 'title', str(project.meta.get('title', ''))
    for key, ref in project.refs.items():
        yield 'refs.json', f'ref {quote(key)} label', ref['label']
    for sid, screen in project.screens.items():
        for zone in screen.get('zones', []):
            yield sid, f'zone {quote(zone["key"])} title', zone['title']
        for link in screen.get('links', []):
            yield sid, f'link {quote(link["label"])}', link['label']
            yield sid, f'link {quote(link["label"])} condition', str(link.get('condition') or '')

    def outline(value, path):
        for key, child in value.items() if isinstance(value, dict) else enumerate(value):
            here = f'{path}.{key}' if isinstance(value, dict) else f'{path}[{key}]'
            if isinstance(child, (dict, list)):
                yield from outline(child, here)
            elif key in OUTLINE_TEXTS and isinstance(child, str):
                yield 'project.json', here, child
    yield from outline(project.meta.get('outline') or {}, 'outline')
    for sid, scenario in project.scenarios.items():
        if isinstance(scenario, dict):
            for key in ('title', 'goal', 'acceptance'):
                yield 'scenarios.json', f'scenario {quote(sid)} {key}', str(scenario.get(key) or '')
            for i, step in enumerate(scenario.get('steps') if isinstance(scenario.get('steps'), list) else []):
                if isinstance(step, dict):
                    yield 'scenarios.json', f'scenario {quote(sid)} step {i + 1} note', str(step.get('note') or '')


def _root(project, sid):
    """The screen a state or a view derives from, through every step of the chain."""
    seen = set()
    while sid in project.screens and sid not in seen and project.screens[sid].get('state_of'):
        seen.add(sid)
        sid = project.screens[sid]['state_of']
    return sid


def _reach(project, frame, entry):
    """Why the note that holds the full form cannot be opened from a frame, or None when it can."""
    if 'ref' in entry:
        if any(element['ref'] == entry['ref'] for element in frame.drawn):
            return None
        return (f'the full form is in the note of ref {quote(entry["ref"])}, which this frame does not draw',
                f'give the line that says it "ref": {quote(entry["ref"])}, or name a reference this frame draws')
    sid = str(entry['zone']).partition('/')[0]
    if _root(project, frame.id) == sid:
        return None
    return (f'the full form is in a zone note of {quote(sid)}, which is another screen',
            'name a zone of this screen, or a reference this frame draws')


def _note(project, entry, bad):
    """Where a keep entry says its full form lives: (file or screen, description, text), or None."""
    if ('ref' in entry) == ('zone' in entry):
        bad('needs "ref" or "zone", one of them', 'name the reference whose purpose, or the zone ("<screen>/<zone key>") '
            'whose why, holds the full form')
        return None
    if 'ref' in entry:
        key = entry['ref']
        if not isinstance(key, str) or key not in project.refs:
            bad(f'ref {key!r} is not a key of refs.json', 'correct the key, or add the reference')
            return None
        return 'refs.json', f'the purpose of ref {quote(key)}', project.refs[key]['purpose']
    sid, _, zone_key = str(entry['zone']).partition('/')
    if sid not in project.screens:
        bad(f'zone {entry["zone"]!r} does not start with a screen id', 'write "<screen>/<zone key>"; the screens are '
            + ', '.join(sorted(project.screens)))
        return None
    zones = {zone['key']: zone for zone in project.screens[sid].get('zones', [])}
    if zone_key not in zones:
        bad(f'zone {entry["zone"]!r}: screen {quote(sid)} declares no zone {quote(zone_key)}',
            f'use one of {", ".join(zones)}' if zones else 'name the screen this one derives from: the zones are declared there')
        return None
    return sid, f'the why of zone {quote(zone_key)}', zones[zone_key]['why']


def _keep(project, frames, entries, bad):
    """Both halves of each statement: the short form on its screens, the full form in its note."""
    found = []
    for i, entry in enumerate(entries):
        def complain(detail, fix, i=i):
            bad(f'keep[{i}]', detail, fix)

        if not isinstance(entry, dict) or not filled(entry.get('short')) or not filled(entry.get('full')) \
                or not _texts(entry.get('screens')):
            complain('needs "short", "screens" and "full"', 'write {"short": "<line on the frame>", "screens": ["<id>"], '
                     '"full": "<wording in the note>", "ref": "<key>"}')
            continue
        for key in sorted(set(entry) - set(KEEP_KEYS)):
            complain(f'unknown property "{key}"', f'use {list(KEEP_KEYS)}')
        subject, drawn = f'keep {quote(entry["short"])}', matcher([entry['short']])
        for sid in entry['screens']:
            if sid not in project.screens:
                complain(f'{sid!r} is not a screen', f'use one of {", ".join(sorted(project.screens))}')
            elif sid in frames and not any(drawn(text) for _, text in frames[sid].copy):
                found.append(Problem('keep_statement', sid, subject, 'no text on the frame contains the short form',
                                     'draw it as one line beside what it limits, or correct the rule'))
        note = _note(project, entry, complain)
        if note and not matcher([entry['full']])(note[2]):
            found.append(Problem('keep_statement', note[0], subject, f'{note[1]} does not contain the full form '
                                 f'{quote(entry["full"])}', 'write the full wording there, or correct the rule'))
        for sid in entry['screens'] if note else ():        # the full wording is one step from each short form
            far = _reach(project, frames[sid], entry) if sid in frames else None
            if far:
                found.append(Problem('keep_statement', sid, subject, *far))
    return found


def _words(entries, bad):
    """rejected word -> preferred word, from the one_word entries."""
    preferred = {}
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict) or set(entry) != {'word', 'not'} or not filled(entry['word']) \
                or not _texts(entry['not']):
            bad(f'one_word[{i}]', 'needs "word" and "not"', 'write {"word": "<the word to use>", "not": ["<rejected synonym>"]}')
            continue
        preferred.update({rejected: entry['word'] for rejected in entry['not']})
    return preferred


def check(project, frames, more=()):
    """The problems the rules file finds. `frames` maps a screen id to its built frame;
    `more` are further texts to read, as (file, subject, text): those of the items."""
    rules, out = project.rules, []

    def bad(subject, detail, fix):
        out.append(Problem('spec', FILE, subject, detail, fix))

    def listed(key, shape):
        value = rules.get(key, [])
        if isinstance(value, list):
            return value
        bad(f'"{key}"', 'not a list', shape)
        return []

    for key in sorted(set(rules) - set(KEYS)):
        bad(f'"{key}"', 'unknown list', f'use {list(KEYS)}')
    out += _keep(project, frames, listed('keep', 'list the statements to keep'), bad)
    forbidden = listed('forbid', 'list the strings that must not appear')
    if not all(filled(text) for text in forbidden):
        bad('"forbid"', 'holds an entry that is not text', 'write each forbidden string as text')
        forbidden = [text for text in forbidden if filled(text)]
    preferred = _words(listed('one_word', 'list {"word": …, "not": […]} entries'), bad)
    forbid, synonym = matcher(forbidden), matcher(preferred)
    # the title counts as frame text: the caption strip draws it on every frame
    texts = [(frame.id, subject, text) for frame in frames.values()
             for subject, text in [('title', frame.title)] + [(f'text {quote(run)}', run) for _, run in frame.copy]]
    texts += list(more)
    for where, subject, text in texts + list(notes(project)) + list(names(project)):
        hit = forbid(text)
        if hit:
            out.append(Problem('forbid', where, subject, f'contains {quote(hit)}, which rules.json forbids'))
        hit = synonym(text)
        if hit:
            out.append(Problem('one_word', where, subject, f'says {quote(hit)}; the word for it is {quote(preferred[hit])}',
                               f'write {quote(preferred[hit])}'))
    return out
