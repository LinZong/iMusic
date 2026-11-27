#!/usr/bin/env python3
"""Remove iMusic build caches and UI test results without touching application libraries."""

from __future__ import annotations

import argparse
from pathlib import Path
import plistlib
import shutil
import sys


ROOT = Path(__file__).resolve().parents[1]


def project_caches(root: Path) -> list[Path]:
    """Select disposable outputs explicitly, preserving SwiftPM settings and lockfiles."""
    paths = [root / name for name in (".build", "build", "Build", "DerivedData")]
    for pattern in (".build-*", ".ci-*"):
        paths.extend(root.glob(pattern))
    web = root / "Web/WiFiUpload"
    paths.extend(web / name for name in (
        "dist", ".vite", ".vite-temp", "coverage", ".npm", "node_modules/.vite",
        "node_modules/.vite-temp", "node_modules/.cache",
    ))
    paths.extend(web.glob("*.tsbuildinfo"))
    paths.extend(root / name / "__pycache__" for name in ("Scripts", "Scripts/tests"))
    return paths


def xcode_caches(root: Path, derived_data: Path) -> list[Path]:
    """Match DerivedData by its workspace metadata rather than a shared name prefix."""
    paths = []
    workspaces = {
        (root / "iMusic.xcodeproj").resolve(),
        (root / "iMusic.xcodeproj/project.xcworkspace").resolve(),
    }
    for candidate in sorted(derived_data.glob("*")):
        if candidate.is_symlink():
            continue
        try:
            with (candidate / "info.plist").open("rb") as source:
                info = plistlib.load(source)
            workspace = info.get("WorkspacePath")
            if isinstance(workspace, str) and Path(workspace).resolve() in workspaces:
                paths.append(candidate)
        except (OSError, ValueError, plistlib.InvalidFileException):
            continue
    return paths


def shared_caches(home: Path) -> list[Path]:
    """List regenerable caches shared by projects; never include all DerivedData."""
    return [home / name for name in (
        "Library/Caches/org.swift.swiftpm",
        "Library/org.swift.swiftpm/cache",
        "Library/Developer/Xcode/DerivedData/ModuleCache.noindex",
        "Library/Developer/Xcode/DerivedData/CompilationCache.noindex",
        "Library/Caches/com.apple.dt.Xcode",
    )]


def clean(paths: list[Path], dry_run: bool) -> int:
    """Delete selected outputs, rejecting symlinked ancestors and reporting each failure."""
    failures = 0
    count = 0
    for path in sorted(set(paths)):
        if not path.exists() and not path.is_symlink():
            continue
        # Never traverse a redirected build/web/cache parent into unrelated files.
        if any(parent.is_symlink() for parent in path.parents):
            print(f"Refusing path with symbolic-link parent: {path}", file=sys.stderr)
            failures += 1
            continue
        print(f"{'Would remove' if dry_run else 'Removing'}: {path}", flush=True)
        if not dry_run:
            try:
                if path.is_symlink() or not path.is_dir():
                    path.unlink()
                else:
                    shutil.rmtree(path)
            except OSError as error:
                print(f"Cannot remove {path}: {error}", file=sys.stderr)
                failures += 1
                continue
        count += 1
    print(f"{'Selected' if dry_run else 'Removed'} {count} paths; {failures} failures.")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    """Clean the checkout containing this script regardless of the working directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Show paths without deleting them")
    parser.add_argument(
        "--shared-caches", action="store_true",
        help="Also clear shared Xcode/SwiftPM caches used by other projects",
    )
    options = parser.parse_args(argv)
    home = Path.home()
    paths = project_caches(ROOT) + xcode_caches(
        ROOT, home / "Library/Developer/Xcode/DerivedData",
    )
    if options.shared_caches:
        paths.extend(shared_caches(home))
    return clean(paths, options.dry_run)


if __name__ == "__main__":
    sys.exit(main())
