import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from voice_harness.release import MANIFEST, VERSION


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("deploy", ROOT / "scripts/deploy.py")
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.source = self.root / deploy.PACKAGE
        self.source.mkdir(parents=True)
        (self.source / "__init__.py").write_text("old", encoding="utf-8")
        self.archive = self.root / "fixture.zip"

    def package(self, extra=None):
        with ZipFile(self.archive, "w") as archive:
            archive.writestr(deploy.PACKAGE + "/__init__.py", "new")
            archive.writestr(deploy.PACKAGE + "/release.json", json.dumps(MANIFEST))
            if extra:
                archive.writestr(extra, "unwanted")
        return dict(archive=self.archive, sha256=hashlib.sha256(self.archive.read_bytes()).hexdigest())

    def test_release_metadata(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
        self.assertIn("version", project["project"]["dynamic"])
        self.assertEqual(project["tool"]["setuptools"]["dynamic"]["version"]["attr"], "voice_harness.release.VERSION")
        self.assertEqual(MANIFEST["ccc"], VERSION)
        for module, app in MANIFEST["android"].items():
            gradle = (ROOT / "android" / module / "build.gradle").read_text("utf-8")
            self.assertIn("release.json", gradle)
            self.assertIn("versionCode releaseInfo.code", gradle)
            self.assertIn("versionName releaseInfo.name", gradle)
            self.assertGreater(app["code"], 0)

    def test_package_preview_rollback_and_private_state(self):
        settings = self.root / "state" / "fixture.md"
        settings.parent.mkdir()
        settings.write_bytes(b"untouched")
        options = self.package()
        deploy.deploy(self.root, **options)
        self.assertEqual((self.source / "__init__.py").read_text(), "old")
        deploy.deploy(self.root, apply=True, **options)
        deploy.deploy(self.root, undo=True)
        self.assertEqual((self.source / "__init__.py").read_text(), "new")
        modified = self.source / "local.py"
        modified.write_text("custom")
        with self.assertRaisesRegex(ValueError, "changed"):
            deploy.deploy(self.root, undo=True, apply=True)
        modified.unlink()
        deploy.deploy(self.root, undo=True, apply=True)
        self.assertEqual((self.source / "__init__.py").read_text(), "old")
        self.assertEqual(settings.read_bytes(), b"untouched")

    def test_interruption_between_renames(self):
        original = Path.rename

        def interrupted(path, destination):
            if path.name == "next":
                raise KeyboardInterrupt
            return original(path, destination)

        with patch.object(Path, "rename", interrupted), self.assertRaises(KeyboardInterrupt):
            deploy.deploy(self.root, apply=True, **self.package())
        self.assertFalse(self.source.exists())
        deploy.deploy(self.root, undo=True, apply=True)
        self.assertEqual((self.source / "__init__.py").read_text(), "old")

    def test_invalid_archive_cannot_change_active_files(self):
        bad = self.package()
        bad["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "checksum"):
            deploy.deploy(self.root, apply=True, **bad)
        for name in ("var/state", "src/voice_harness/../../state", "src/voice_harness/a:stream"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                deploy.deploy(self.root, apply=True, **self.package(name))
        self.assertEqual((self.source / "__init__.py").read_text(), "old")

    def test_git_clean_fast_forward_and_detached_rollback(self):
        def git(*args):
            return deploy.git(self.root, *args)

        git("init", "--quiet")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "commit.gpgsign", "false")
        git("add", "src")
        git("commit", "-qm", "before")
        first = git("rev-parse", "HEAD")
        git("switch", "-c", "candidate")
        (self.source / "release.json").write_text(json.dumps(MANIFEST))
        git("add", "src")
        git("commit", "-qm", "after")
        last = git("rev-parse", "HEAD")
        git("switch", "-c", "production", first)
        dirty = self.root / "operator.md"
        dirty.write_text("private")
        with self.assertRaisesRegex(ValueError, "local changes"):
            deploy.deploy(self.root, commit=last, apply=True)
        dirty.unlink()
        deploy.deploy(self.root, commit=last, apply=True)
        self.assertEqual(git("rev-parse", "HEAD"), last)
        deploy.deploy(self.root, undo=True, apply=True)
        self.assertEqual(git("rev-parse", "HEAD"), first)
        self.assertEqual(git("rev-parse", "production"), last)
        self.assertFalse(git("branch", "--show-current"))
