"""Version display and the GitHub release update check."""

import hashlib
import io
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from module import app_update as U
from module.version import __version__

ROOT = Path(__file__).resolve().parents[2]


def api(tag="v0.0.5", assets=None, **extra):
    return {"tag_name": tag, "html_url": f"https://github.com/x/releases/{tag}", "assets": assets or [], **extra}


def make_zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buffer.getvalue()


class VersionTests(unittest.TestCase):
    def test_version_is_declared_everywhere(self):
        self.assertEqual(U.parse_version(__version__), U.installed_version(ROOT))
        args = (ROOT / "module/config_alasio/aes/aes.args.yaml").read_text(encoding="utf-8")
        self.assertRegex(args, rf"Version:\s+value: {re.escape(__version__)}\s")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"AES-en-v{__version__}-x64.zip", readme)

    def test_parse(self):
        self.assertEqual((0, 0, 4), U.parse_version("AES-en-v0.0.4"))
        self.assertEqual((), U.parse_version("nightly"))
        self.assertGreater(U.parse_version("v0.0.10"), U.parse_version("v0.0.9"))


class ReleaseTests(unittest.TestCase):
    def test_update_asset_is_found(self):
        asset = {"name": "AES-en-v0.0.5-update.zip", "browser_download_url": "https://x/u.zip",
                 "size": 10, "digest": "sha256:abc"}
        full = {"name": "AES-en-v0.0.5-x64.zip", "browser_download_url": "https://x/f.zip", "size": 9}
        release = U.release_from_api(api(assets=[full, asset]))
        self.assertEqual((0, 0, 5), release.version)
        self.assertEqual("https://x/u.zip", release.asset_url)
        self.assertEqual("abc", release.asset_sha256)

    def test_drafts_and_prereleases_are_ignored(self):
        self.assertIsNone(U.release_from_api(api(draft=True)))
        self.assertIsNone(U.release_from_api(api(prerelease=True)))

    def test_archive_paths_are_restricted(self):
        for name in ("module/a.py", "tasks/x/y.py", "assets/global_en/a.png", "aes.py", "config/template.json"):
            self.assertTrue(U._allowed(name), name)
        for name in ("../evil.py", "/abs.py", "C:/x.py", "toolkit/python.exe", "config/user.db", "module/../../x"):
            self.assertFalse(U._allowed(name), name)


class RunCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "module").mkdir()
        (self.root / "module/version.py").write_text('__version__ = "0.0.4"\n')
        self.state = patch.object(U, "STATE_FILE", self.root / "state.json")
        self.state.start()
        self.log = MagicMock()
        self.release = U.Release("v0.0.5", (0, 0, 5), "https://example/r", "u.zip", "https://x/u.zip", 10, "aa")

    def tearDown(self):
        self.state.stop()
        self.tmp.cleanup()

    def run_check(self, mode="notify", **kw):
        kw.setdefault("fetch", lambda: self.release)
        return U.run_check(mode, self.log, (0, 0, 4), root=self.root, **kw)

    def test_notify_logs_the_link(self):
        self.assertEqual("available", self.run_check())
        self.assertIn("https://example/r", self.log.warning.call_args.args[0])

    def test_up_to_date(self):
        self.release = U.Release("v0.0.4", (0, 0, 4), "u")
        self.assertEqual("uptodate", self.run_check())

    def test_never_does_not_contact_github(self):
        fetch = MagicMock()
        self.assertEqual("never", self.run_check("never", fetch=fetch))
        fetch.assert_not_called()

    def test_checks_are_throttled(self):
        self.run_check()
        fetch = MagicMock()
        self.assertEqual("skipped", self.run_check(fetch=fetch))
        fetch.assert_not_called()
        self.assertEqual("available", self.run_check(force=True))

    def test_network_failure_is_not_fatal(self):
        def boom():
            raise OSError("offline")
        self.assertEqual("failed", self.run_check(fetch=boom))

    def test_install_mode(self):
        install = MagicMock(return_value=True)
        self.assertEqual("installed", self.run_check("install", install=install))
        install.assert_called_once()

    def test_git_checkout_is_never_overwritten(self):
        (self.root / ".git").mkdir()
        install = MagicMock()
        self.assertEqual("available", self.run_check("install", install=install))
        install.assert_not_called()

    def test_restart_hint_after_an_update(self):
        (self.root / "module/version.py").write_text('__version__ = "0.0.5"\n')
        fetch = MagicMock()
        self.assertEqual("restart", self.run_check(fetch=fetch))
        fetch.assert_not_called()


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "module").mkdir()
        (self.root / "module/version.py").write_text('__version__ = "0.0.4"\n')
        (self.root / "config").mkdir()
        (self.root / "config/user.db").write_text("keep")

    def tearDown(self):
        self.tmp.cleanup()

    def release(self, data, sha=None):
        return U.Release("v0.0.5", (0, 0, 5), "u", "u.zip", "https://x/u.zip", len(data),
                         sha or hashlib.sha256(data).hexdigest())

    def install(self, data, release):
        response = MagicMock()
        response.__enter__.return_value = response
        response.iter_content.return_value = [data]
        with patch("requests.get", return_value=response):
            return U.install_update(release, self.root, log=lambda *_: None)

    def test_files_are_replaced_and_user_data_is_kept(self):
        data = make_zip({"module/version.py": '__version__ = "0.0.5"\n', "tasks/new.py": "x = 1\n"})
        self.assertTrue(self.install(data, self.release(data)))
        self.assertEqual((0, 0, 5), U.installed_version(self.root))
        self.assertTrue((self.root / "tasks/new.py").exists())
        self.assertEqual("keep", (self.root / "config/user.db").read_text())

    def test_bad_checksum_changes_nothing(self):
        data = make_zip({"module/version.py": '__version__ = "0.0.5"\n'})
        self.assertFalse(self.install(data, self.release(data, sha="0" * 64)))
        self.assertEqual((0, 0, 4), U.installed_version(self.root))

    def test_unexpected_path_changes_nothing(self):
        data = make_zip({"module/version.py": '__version__ = "0.0.5"\n', "toolkit/python.exe": "bad"})
        self.assertFalse(self.install(data, self.release(data)))
        self.assertEqual((0, 0, 4), U.installed_version(self.root))
        self.assertFalse((self.root / "toolkit").exists())

    def test_release_without_checksum_is_refused(self):
        release = U.Release("v0.0.5", (0, 0, 5), "u", "u.zip", "https://x/u.zip", 10, "")
        self.assertFalse(U.install_update(release, self.root, log=lambda *_: None))


if __name__ == "__main__":
    unittest.main()
