"""Keep destructive cleanup limited to disposable project outputs."""

import contextlib
import io
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clean_caches import clean, project_caches, xcode_caches


class CacheCleanupTests(unittest.TestCase):
    """Exercise deletion and ownership boundaries using temporary fixtures only."""

    def test_cleanup_preserves_sources_settings_dependencies_and_linked_originals(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for name in (
                ".build/debug/object", ".build-ui-tests/Results/run/Tests.xcresult/data",
                "Web/WiFiUpload/node_modules/.vite/cache", "Sources/music.wav",
                "Package.resolved", ".swiftpm/configuration/settings.json",
                "Web/WiFiUpload/node_modules/vite/package.json", "Web/WiFiUpload/package-lock.json",
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture")
            originals = root / "Sources"
            (root / ".build-linked").symlink_to(originals, target_is_directory=True)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(clean(project_caches(root), dry_run=False), 0)
            self.assertFalse((root / ".build").exists())
            self.assertFalse((root / ".build-ui-tests").exists())
            self.assertFalse((root / ".build-linked").is_symlink())
            self.assertFalse((root / "Web/WiFiUpload/node_modules/.vite").exists())
            for name in (
                "Sources/music.wav", "Package.resolved", ".swiftpm/configuration/settings.json",
                "Web/WiFiUpload/node_modules/vite/package.json", "Web/WiFiUpload/package-lock.json",
            ):
                self.assertTrue((root / name).is_file(), name)

    def test_dry_run_and_symlink_parent_cannot_delete_external_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            cache = root / "external/.vite"
            cache.mkdir(parents=True)
            (root / "node_modules").symlink_to(cache.parent, target_is_directory=True)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(clean([cache], dry_run=True), 0)
                self.assertTrue(cache.is_dir())
                self.assertEqual(clean([root / "node_modules/.vite"], dry_run=False), 1)
            self.assertTrue(cache.is_dir())

    def test_derived_data_requires_matching_workspace_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            derived = root / "DerivedData"
            for name, workspace in (
                ("iMusic-owned", root / "iMusic.xcodeproj/project.xcworkspace"),
                ("iMusic-unrelated", root / "other/iMusic.xcodeproj/project.xcworkspace"),
            ):
                directory = derived / name
                directory.mkdir(parents=True)
                with (directory / "info.plist").open("wb") as output:
                    plistlib.dump({"WorkspacePath": str(workspace)}, output)
            (derived / "ModuleCache.noindex").mkdir()
            self.assertEqual(xcode_caches(root, derived), [derived / "iMusic-owned"])


if __name__ == "__main__":
    unittest.main()
