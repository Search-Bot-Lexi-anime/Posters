#!/usr/bin/env python3
"""Validate the poster manifest, Python lookup table, and immutable asset snapshot."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "posters.json"
PYTHON_INDEX_PATH = ROOT / "posters.py"
ASSET_DIR = ROOT / "posters"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
PIN_RE = re.compile(r"^https://cdn\.jsdelivr\.net/gh/Search-Bot-Lexi-anime/Posters@([0-9a-f]{40})/posters/$")


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def image_signature(path: Path) -> bool:
    data = path.read_bytes()[:16]
    suffix = path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return data.startswith(b"\xff\xd8\xff")
    if suffix == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if suffix == ".webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def main() -> None:
    if not MANIFEST_PATH.is_file() or not PYTHON_INDEX_PATH.is_file() or not ASSET_DIR.is_dir():
        fail("Expected posters.json, posters.py, and the posters/ directory")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest.get("version") != 1:
        fail("Unsupported posters.json version; update the website consumer before changing it")

    base_url = manifest.get("base_url", "")
    pin_match = PIN_RE.fullmatch(base_url)
    if not pin_match:
        fail("base_url must be a jsDelivr URL pinned to a 40-character immutable commit SHA")

    mapping = manifest.get("posters")
    if not isinstance(mapping, dict) or not mapping:
        fail("posters must be a non-empty object")

    for slug, filename in mapping.items():
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            fail(f"Invalid anime slug: {slug!r}")
        if not isinstance(filename, str) or Path(filename).name != filename or Path(filename).suffix.lower() not in IMAGE_SUFFIXES:
            fail(f"Invalid poster filename for {slug}: {filename!r}")

    filenames = list(mapping.values())
    if len(filenames) != len(set(filenames)):
        fail("Two anime slugs point to the same poster filename")

    assets = sorted(p for p in ASSET_DIR.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
    actual_names = {p.name for p in assets}
    expected_names = set(filenames)
    missing = sorted(expected_names - actual_names)
    unindexed = sorted(actual_names - expected_names)
    if missing:
        fail("Manifest references missing image files: " + ", ".join(missing[:10]))
    if unindexed:
        fail("Image files missing from manifest: " + ", ".join(unindexed[:10]))

    for asset in assets:
        if not image_signature(asset):
            fail(f"Image extension/signature mismatch or corrupt image: {asset.relative_to(ROOT)}")

    module = ast.parse(PYTHON_INDEX_PATH.read_text(encoding="utf-8"))
    assignments = {}
    for node in module.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in {"POSTER_BASE_URL", "POSTERS"}:
                    assignments[target.id] = ast.literal_eval(node.value)
    if str(assignments.get("POSTER_BASE_URL", "")).rstrip("/") != base_url.rstrip("/"):
        fail("posters.py POSTER_BASE_URL does not match posters.json base_url")
    if assignments.get("POSTERS") != mapping:
        fail("posters.py POSTERS mapping does not exactly match posters.json")

    pinned_sha = pin_match.group(1)
    try:
        subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", pinned_sha], cwd=ROOT, check=True, capture_output=True)
        subprocess.run(["git", "cat-file", "-e", f"{pinned_sha}^{{commit}}"], cwd=ROOT, check=True, capture_output=True)
        pinned_paths = subprocess.run(
            ["git", "ls-tree", "-r", "--name-only", pinned_sha],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError):
        fail(f"Pinned asset commit {pinned_sha} is not available in Git history; keep full history in CI")

    pinned_names = {Path(path).name for path in pinned_paths if path.startswith("posters/") and Path(path).suffix.lower() in IMAGE_SUFFIXES}
    if pinned_names != expected_names:
        missing_pinned = sorted(expected_names - pinned_names)
        extra_pinned = sorted(pinned_names - expected_names)
        fail(f"Immutable CDN snapshot mismatch: found {len(pinned_names)} poster files, expected {len(expected_names)}; missing={missing_pinned[:5]}; extra={extra_pinned[:5]}; sample_paths={pinned_paths[:5]}")

    total_bytes = sum(p.stat().st_size for p in assets)
    print(f"Poster validation passed: {len(mapping)} mapped images, {total_bytes / 1024 / 1024:.1f} MiB")
    print(f"Immutable CDN snapshot: {pinned_sha}")


if __name__ == "__main__":
    main()
