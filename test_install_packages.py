"""The package install must survive a package server that hangs (26 Dec 2026)."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('install-packages.sh')


class InstallPackages(unittest.TestCase):
    def run_with(self, apt):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            log, mirrors = folder / 'log', folder / 'mirrors.txt'
            mirrors.write_text('http://azure.archive.ubuntu.com/ubuntu/\tpriority:1\nhttps://archive.ubuntu.com/ubuntu/\tpriority:2\n')
            for name, body in {'sudo': '[ "$1" = rm ] && exit 0\nexec "$@"', 'apt-get': f'echo "$*" >> {log}\n{apt}'}.items():
                (folder / name).write_text('#!/bin/bash\n' + body + '\n')
                (folder / name).chmod(0o755)
            env = dict(os.environ, PATH=f"{folder}:{os.environ['PATH']}", PACKAGE_LIST_SECONDS='1',
                       PACKAGE_FETCH_SECONDS='1', PACKAGE_MIRRORS=str(mirrors), MIRRORS=str(mirrors))
            start = time.monotonic()
            done = subprocess.run(['bash', str(SCRIPT), 'ffmpeg'], env=env, capture_output=True, text=True, timeout=60)
            return done, time.monotonic() - start, log.read_text().splitlines(), mirrors.read_text()

    def test_first_try_is_enough_when_the_server_answers(self):
        done, _, calls, mirrors = self.run_with('exit 0')
        self.assertEqual(done.returncode, 0)
        self.assertEqual(len(calls), 3)
        self.assertIn('azure', mirrors)

    def test_a_hanging_mirror_is_cut_off_and_left(self):
        done, seconds, _, mirrors = self.run_with('grep -q azure "$MIRRORS" && sleep 30\nexit 0')
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn('installed on try 2', done.stdout)
        self.assertNotIn('azure', mirrors)
        self.assertLess(seconds, 15)

    def test_it_gives_up_with_an_error_when_nothing_answers(self):
        done, seconds, _, mirrors = self.run_with('sleep 30')
        self.assertEqual(done.returncode, 1)
        self.assertIn('could not install ffmpeg after 3 tries', done.stderr)
        self.assertIn('archive.ubuntu.com', mirrors)
        self.assertLess(seconds, 30)

    def test_the_install_itself_is_never_cut_off(self):
        done, _, _, _ = self.run_with('case "$*" in *--no-download*) sleep 3;; esac\nexit 0')
        self.assertEqual(done.returncode, 0)
        self.assertIn('installed on try 1', done.stdout)


if __name__ == '__main__':
    unittest.main()
