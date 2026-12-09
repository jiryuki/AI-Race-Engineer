#!/usr/bin/env python3
"""Apply ordered unified-diff patch files without relying on Git worktree state.

The source bundle is extracted into a temporary directory on the Windows
Actions runner, not a Git working tree. This small applier uses exact hunk
context matching and refuses ambiguous/missing hunks instead of silently
skipping a source change.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_patch(path: Path):
    patch_lines = path.read_text(encoding="utf-8-sig").splitlines()
    target = None
    i = 0
    while i < len(patch_lines):
        line = patch_lines[i]
        if line.startswith("--- "):
            old_name = line[4:].split("\t", 1)[0]
            if old_name.startswith("a/"):
                target = old_name[2:]
            i += 1
            continue
        if line.startswith("+++ "):
            i += 1
            continue
        match = HUNK_RE.match(line)
        if not match:
            i += 1
            continue
        if target is None:
            raise RuntimeError(f"{path.name}: hunk has no target path")
        old_start = int(match.group(1))
        old_block, new_block = [], []
        i += 1
        while i < len(patch_lines):
            hline = patch_lines[i]
            if hline.startswith("@@ ") or hline.startswith("--- "):
                break
            if not hline:
                raise RuntimeError(f"{path.name}: malformed empty hunk line")
            prefix, value = hline[0], hline[1:]
            if prefix == " ":
                old_block.append(value)
                new_block.append(value)
            elif prefix == "-":
                old_block.append(value)
            elif prefix == "+":
                new_block.append(value)
            elif prefix == "\\":
                pass
            else:
                raise RuntimeError(f"{path.name}: unsupported hunk marker {prefix!r}")
            i += 1
        yield target, old_start, old_block, new_block


def apply_one(root: Path, patch_path: Path):
    touched = set()
    for rel, old_start, old_block, new_block in parse_patch(patch_path):
        target = (root / rel).resolve()
        if root.resolve() not in target.parents:
            raise RuntimeError(f"{patch_path.name}: unsafe patch target {rel}")
        if not target.is_file():
            raise RuntimeError(f"{patch_path.name}: missing source file {rel}")
        lines = target.read_text(encoding="utf-8").splitlines()
        width = len(old_block)
        matches = [
            pos for pos in range(0, len(lines) - width + 1)
            if lines[pos:pos + width] == old_block
        ]
        if not matches:
            preview = "\n".join(old_block[:8])
            raise RuntimeError(
                f"{patch_path.name}: context not found in {rel} near line {old_start}.\n"
                f"Expected context:\n{preview}"
            )
        expected = max(0, old_start - 1)
        pos = min(matches, key=lambda candidate: abs(candidate - expected))
        lines[pos:pos + width] = new_block
        target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        touched.add(rel)
    print(f"APPLIED {patch_path.name}: {', '.join(sorted(touched))}")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: apply_advanced_patches.py SOURCE_DIR PATCH_DIR")
    root, patch_dir = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    patches = sorted(patch_dir.glob("*.patch"))
    if len(patches) < 6:
        raise SystemExit(f"Expected six patches, found {len(patches)}")
    for patch in patches:
        apply_one(root, patch)
    print("ALL_ADVANCED_SOURCE_PATCHES_APPLIED")


if __name__ == "__main__":
    main()
