"""The configuration: where projects, build output and fonts live, which browser commands
run, and the local rules a site adds to the core checks.

Lookup order, the first one found wins:

1. the JSON file the WF_BINDING environment variable names;
2. `local/wireframe.json` in the skill folder;
3. `wireframe.json` in the current directory;
4. the built-in defaults below.

A relative path in a file is read against that file's folder; a default path against the
current directory. No other module knows a path outside the skill folder, and every path a
command touches is checked here against the two roots.
"""
import json
import os
import pathlib
import re

SKILL = pathlib.Path(__file__).resolve().parent.parent
FILE_NAME = 'wireframe.json'
LOCAL_FILE = SKILL / 'local' / FILE_NAME
DEFAULT_COMMANDS = {
    'shot': ['node', '{script}', '--html', '{html}', '--out', '{out}', '--widths', '{widths}', '--hash', '{hash}'],
    'capture': ['node', '{script}', '--url', '{url}', '--out', '{out}'],
}
DEFAULTS = {
    'output_root': './wireframes',
    'work_root': './.wireframe-work',
    'fonts_dir': str(SKILL / 'assets' / 'fonts'),
    'commands': DEFAULT_COMMANDS,
    'deny_names': None,
    'leak_patterns': [],
    'browser_args': [],
    'capture_locale': None,
    'require_proxy': False,
    'evidence_label': 'Location',
}
KEYS = set(DEFAULTS)
CORE_DENY = re.compile(r'^[._]')        # hidden and private-by-convention names are always refused
LOCALE = re.compile(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*')
FIX = (f'Fix the file, or remove it to use the defaults; the keys are {sorted(KEYS)} '
       '(see references/setup.md).')


class Refused(Exception):
    """A path or a configuration the engine will not work with."""


class Binding:
    """The loaded configuration. `source` is the file it came from, or None for the defaults."""

    def __init__(self, data, base, source=None):
        self.source = source
        where = f'{source}' if source else 'the built-in defaults'
        if not isinstance(data, dict):
            raise Refused(f'{where}: the configuration must be a JSON object. {FIX}')
        unknown = sorted(set(data) - KEYS)
        if unknown:
            raise Refused(f'{where}: unknown keys {unknown}. {FIX}')
        merged = {**DEFAULTS, **data}

        def folder(key):
            value = merged[key]
            if not isinstance(value, str) or not value.strip():
                raise Refused(f'{where}: "{key}" must be a path (text). {FIX}')
            path = pathlib.Path(os.path.expanduser(value))
            return pathlib.Path(os.path.realpath(path if path.is_absolute() else base / path))

        self.output_root = folder('output_root')
        self.work_root = folder('work_root')
        self.fonts_dir = folder('fonts_dir')
        commands = merged['commands']
        if not isinstance(commands, dict) or not all(
                isinstance(v, list) and v and all(isinstance(a, str) for a in v) for v in commands.values()):
            raise Refused(f'{where}: "commands" maps a name to a non-empty list of arguments. {FIX}')
        self.commands = commands
        deny = merged['deny_names']
        try:
            self.deny_names = re.compile(deny) if deny else None
        except (re.error, TypeError) as error:
            raise Refused(f'{where}: "deny_names" is not a regular expression ({error}). {FIX}') from error
        self.leak_patterns = []
        patterns = merged['leak_patterns']
        if not isinstance(patterns, list):
            raise Refused(f'{where}: "leak_patterns" is a list of regular expressions. {FIX}')
        for at, entry in enumerate(patterns):
            name, pattern = (entry.get('name'), entry.get('pattern')) if isinstance(entry, dict) else (f'leak_patterns[{at}]', entry)
            if not isinstance(name, str) or not name or not isinstance(pattern, str) or not pattern \
                    or isinstance(entry, dict) and set(entry) - {'name', 'pattern'}:
                raise Refused(f'{where}: "leak_patterns" item {at} must be a regular expression, or '
                              f'{{"name": …, "pattern": …}}. {FIX}')
            try:
                self.leak_patterns.append((name, re.compile(pattern, re.M)))
            except re.error as error:
                raise Refused(f'{where}: "leak_patterns" item {at} is not a regular expression ({error}). {FIX}') from error
        args = merged['browser_args']
        if not isinstance(args, list) or not all(isinstance(a, str) and a.startswith('--') for a in args):
            raise Refused(f'{where}: "browser_args" is a list of Chrome flags, each starting with "--". {FIX}')
        self.browser_args = args
        locale = merged['capture_locale']
        if locale is not None and not (isinstance(locale, str) and LOCALE.fullmatch(locale)):
            raise Refused(f'{where}: "capture_locale" is a language tag such as "en-US". {FIX}')
        self.capture_locale = locale
        if not isinstance(merged['require_proxy'], bool):
            raise Refused(f'{where}: "require_proxy" is true or false. {FIX}')
        self.require_proxy = merged['require_proxy']
        label = merged['evidence_label']
        if not isinstance(label, str) or not label.strip() or '|' in label:
            raise Refused(f'{where}: "evidence_label" is a short column title without "|". {FIX}')
        self.evidence_label = label

    def project(self, name):
        """The folder of a project. It lives under output_root, wherever the caller stands."""
        return guard(name, self.output_root, self.deny_names)

    def work(self, project_dir, *parts):
        """A path in the project's build folder under work_root."""
        return guard(pathlib.Path(project_dir.name, *parts), self.work_root, self.deny_names)

    def inside(self, path):
        """A path the caller names freely; it must lie in one of the two roots.

        A relative path is read first against the current directory (so a path that starts
        with the root's own folder, such as `.wireframe-work/<folder>/preview.html`, works),
        then against each root. Only the parts below the matched root are checked for
        private names; the root itself and its parents are the configuration's choice."""
        given = pathlib.Path(path)
        if '..' in given.parts:
            raise Refused(f'{path}: ".." is not allowed')
        roots = (self.work_root, self.output_root)
        if not given.is_absolute():
            here = pathlib.Path(os.path.abspath(given))
            for root in roots:
                if _within(here, root) is not None:
                    return guard(here, root, self.deny_names, shown=path)
        for root in roots:
            if _within(given, root) is not None:
                return guard(given, root, self.deny_names)
        raise Refused(f'{path}: outside the output and work roots')


Config = Binding


def find(env=None, cwd=None):
    """The configuration file in force, or None for the defaults."""
    env = os.environ if env is None else env
    named = env.get('WF_BINDING')
    if named:
        path = pathlib.Path(os.path.expanduser(named))
        if not path.is_file():
            raise Refused(f'WF_BINDING names {path}, which is not a file. Point it at a JSON configuration, '
                          'or unset it to use local/wireframe.json, ./wireframe.json or the defaults.')
        return path
    for path in (LOCAL_FILE, pathlib.Path(cwd or os.getcwd()) / FILE_NAME):
        if path.is_file():
            return path
    return None


def load(env=None, cwd=None):
    """The configuration, read in the lookup order of this module."""
    path = find(env, cwd)
    if path is None:
        return Binding({}, pathlib.Path(cwd or os.getcwd()))
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except OSError as error:
        raise Refused(f'{path} cannot be read: {error.strerror or error}. {FIX}') from error
    except json.JSONDecodeError as error:
        raise Refused(f'{path} is not valid JSON (line {error.lineno}, column {error.colno}: {error.msg}). {FIX}') from error
    return Binding(data, path.resolve().parent, path)


def _within(path, root):
    """`path` relative to `root`, or None. The root may be reached through a symlink (a
    system temp folder often is); nothing below the root may be one."""
    path = pathlib.Path(path)
    full = pathlib.Path(os.path.abspath(path if path.is_absolute() else root / path))
    for prefix in (full, *full.parents):
        if os.path.realpath(prefix) == str(root):
            return full.relative_to(prefix)
    return None


def guard(path, root, deny=None, shown=None):
    """Return `path` inside `root`, or refuse it: no "..", no symlink, no hidden name, and no
    name the configuration's `deny_names` matches. Only the parts below `root` are checked;
    the root's own name (often hidden, such as `.wireframe-work`) is not. `shown` is the
    path as the caller wrote it, for messages."""
    shown = path if shown is None else shown
    if '..' in pathlib.Path(path).parts:
        raise Refused(f'{shown}: ".." is not allowed')
    relative = _within(path, root)
    if relative is None:
        raise Refused(f'{shown}: outside {root}')
    step = root
    for part in relative.parts:
        step = step / part
        if CORE_DENY.search(part) or deny is not None and deny.search(part):
            raise Refused(f'{shown}: "{part}" looks private')
        if step.is_symlink():
            raise Refused(f'{shown}: "{part}" is a symlink')
    return step
