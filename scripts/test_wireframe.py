"""Engine commands that need no browser and no fonts: drop, and the placeholders of a configured command.

Run from the skill folder: python3 -B -m unittest discover -s scripts -p 'test_*.py'
"""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_binding  # noqa: E402
import wireframe   # noqa: E402


class DropTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        top = pathlib.Path(os.path.realpath(self._tmp.name))
        self.binding = wf_binding.Binding({'output_root': 'out', 'work_root': 'work'}, top)
        self.src = top / 'out' / 'seats' / 'src'
        self.shelf = top / 'work' / 'seats' / 'dropped'
        self._spec('project.json', {'title': 'Seats', 'app': {'entries': [{'target': 'rooms'}]}})
        for sid, extra in (('rooms', {}), ('seats', {}), ('seats-full', {'state_of': 'seats'})):
            self._spec(f'screens/{sid}.json', {'id': sid, **extra})

    def tearDown(self):
        self._tmp.cleanup()

    def _spec(self, name, data):
        path = self.src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding='utf-8')

    def _drop(self, *screens):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = wireframe.drop(wireframe.parser().parse_args(['drop', 'seats', *screens]), self.binding)
        return code, out.getvalue()

    def test_moves_the_file_and_lists_what_still_names_it(self):
        before = (self.src / 'screens' / 'seats.json').read_bytes()
        code, said = self._drop('seats')
        self.assertEqual(code, wireframe.CLEAN)
        self.assertFalse((self.src / 'screens' / 'seats.json').exists())
        self.assertEqual((self.shelf / 'seats.json').read_bytes(), before)
        self.assertIn("'seats' at screens/seats-full.json state_of", said)
        self.assertIn('1 screen moved · 1 mention left in src/', said)

    def test_a_group_dropped_together_names_nothing_left(self):
        _, said = self._drop('seats', 'seats-full')
        self.assertIn('2 screens moved · 0 mentions left', said)
        self.assertNotIn('named', said)

    def test_nested_names_are_found(self):
        _, said = self._drop('rooms')
        self.assertIn("'rooms' at project.json app.entries[0].target", said)

    def test_an_earlier_drop_is_never_overwritten(self):
        self._drop('rooms')
        self._spec('screens/rooms.json', {'id': 'rooms', 'title': 'again'})
        self._drop('rooms')
        self.assertNotIn('again', (self.shelf / 'rooms.json').read_text(encoding='utf-8'))
        self.assertIn('again', (self.shelf / 'rooms-2.json').read_text(encoding='utf-8'))

    def test_one_unknown_id_moves_nothing(self):
        with self.assertRaisesRegex(wf_binding.Refused, 'nothing was moved'):
            self._drop('rooms', 'lobby')
        self.assertTrue((self.src / 'screens' / 'rooms.json').is_file())
        self.assertFalse(self.shelf.exists())

    def test_ids_that_are_paths_or_private_are_refused(self):
        for sid in ('../project', '.hidden', '_draft', 'Rooms'):
            with self.assertRaises(wf_binding.Refused):
                self._drop(sid)
        self.assertFalse(self.shelf.exists())


class PlaceholderTest(unittest.TestCase):
    def test_skill_prefix_and_whole_placeholders(self):
        binding = wf_binding.Binding({'browser_args': ['--no-sandbox']}, pathlib.Path.cwd())
        argv = wireframe._argv(['node', '{script}', '--fixture', '{skill}/evals/page.html', '--x', 'a{skill}/b'],
                               {'{script}': 'shot.mjs'}, binding, '--locale', 'en-US')
        self.assertEqual(argv, ['node', 'shot.mjs', '--fixture', str(wireframe.SCRIPTS.parent / 'evals' / 'page.html'),
                                '--x', 'a{skill}/b', '--browser-arg', '--no-sandbox', '--locale', 'en-US'])


if __name__ == '__main__':
    unittest.main()
