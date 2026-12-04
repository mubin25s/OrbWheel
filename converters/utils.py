"""Shared path and helper utilities for OrbConvert."""

from pathlib import Path


def unique_output_path(target: Path) -> Path:
    """Return a non-colliding output path by appending (1), (2), ... if needed."""
    if not target.exists():
        return target
    stem = target.stem
    suffix = target.suffix
    parent = target.parent
    counter = 1
    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def unique_dir_path(target: Path) -> Path:
    """Return a non-colliding directory path."""
    if not target.exists():
        return target
    counter = 1
    while True:
        candidate = target.parent / f"{target.name} ({counter})"
        if not candidate.exists():
            return candidate
        counter += 1
