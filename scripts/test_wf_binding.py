"""Path checks of wf_binding: a hidden root folder is allowed, hidden names below it are not.

Run from the skill folder: python3 -B -m unittest discover -s scripts -p 'test_*.py'
"""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wf_binding  # noqa: E402


class InsideTest(unittest.TestCase):
    def setUp(self):
        self._cwd = os.getcwd()
        self._tmp = tempfile.TemporaryDirectory()
        self.project = pathlib.Path(os.path.realpath(self._tmp.name))
        page = self.project / '.wireframe-work' / 'seats' / 'preview.html'
        page.parent.mkdir(parents=True)
        page.write_text('<!doctype html>', encoding='utf-8')
        secret = self.project / '.wireframe-work' / '.secret' / 'preview.html'
        secret.parent.mkdir(parents=True)
        secret.write_text('<!doctype html>', encoding='utf-8')
        self.page = page
        self.binding = wf_binding.Binding({}, self.project)
        os.chdir(self.project)

    def tearDown(self):
        os.chdir(self._cwd)
        self._tmp.cleanup()

    def test_dot_root_named_from_the_project_is_accepted(self):
        self.assertEqual(self.binding.inside('.wireframe-work/seats/preview.html'), self.page)

    def test_root_relative_and_absolute_paths_are_accepted(self):
        self.assertEqual(self.binding.inside('seats/preview.html'), self.page)
        self.assertEqual(self.binding.inside(str(self.page)), self.page)

    def test_hidden_part_below_the_root_is_refused(self):
        for path in ('.wireframe-work/.secret/preview.html', '.secret/preview.html',
                     str(self.project / '.wireframe-work' / '.secret' / 'preview.html')):
            with self.assertRaisesRegex(wf_binding.Refused, '".secret" looks private'):
                self.binding.inside(path)

    def test_parent_steps_and_outside_paths_are_refused(self):
        with self.assertRaisesRegex(wf_binding.Refused, r'"\.\." is not allowed'):
            self.binding.inside('.wireframe-work/../outside.html')
        with self.assertRaises(wf_binding.Refused):
            self.binding.inside('/etc/hosts')


if __name__ == '__main__':
    unittest.main()
