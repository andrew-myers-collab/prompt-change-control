"""Unified diff of two files or two folders."""
import difflib
import os
from dataclasses import dataclass, field

from pcc.hashing import folder_files, normalize
from pcc.register import InputError


@dataclass
class DiffResult:
    same: bool
    added: list = field(default_factory=list)
    removed: list = field(default_factory=list)
    changed: list = field(default_factory=list)
    binary_changed: list = field(default_factory=list)
    lines_changed: int = 0  # count of + and - lines in all unified diffs
    text: str = ""


def _label(prefix, path):
    return f"{prefix}/{path}".replace("\\", "/")


def _compare(old_path, new_path, a_label, b_label, context):
    """Return (state, diff lines). State is same, changed, or binary."""
    with open(old_path, "rb") as f:
        old = normalize(f.read())
    with open(new_path, "rb") as f:
        new = normalize(f.read())
    if old == new:
        return "same", []
    try:
        old_lines = old.decode("utf-8").split("\n")
        new_lines = new.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return "binary", []
    lines = list(difflib.unified_diff(old_lines, new_lines, a_label, b_label, n=context, lineterm=""))
    return "changed", lines


def _count(lines):
    return sum(1 for ln in lines[2:] if ln[:1] in "+-" and ln)


def diff_paths(old, new, context=3):
    for p in (old, new):
        if not os.path.exists(p):
            raise FileNotFoundError(p)
    if os.path.isdir(old) != os.path.isdir(new):
        raise InputError("cannot compare a file with a folder")
    if not os.path.isdir(old):
        state, lines = _compare(old, new, _label("a", old), _label("b", new), context)
        if state == "same":
            return DiffResult(True)
        if state == "binary":
            return DiffResult(False, binary_changed=[old], text=f"binary changed: {old}")
        return DiffResult(False, changed=[old], lines_changed=_count(lines), text="\n".join(lines))

    old_files = dict(folder_files(old))
    new_files = dict(folder_files(new))
    res = DiffResult(True)
    res.added = sorted(set(new_files) - set(old_files))
    res.removed = sorted(set(old_files) - set(new_files))
    bodies = []
    for rel in sorted(set(old_files) & set(new_files)):
        state, lines = _compare(old_files[rel], new_files[rel], f"a/{rel}", f"b/{rel}", context)
        if state == "changed":
            res.changed.append(rel)
            res.lines_changed += _count(lines)
            bodies.extend(lines)
        elif state == "binary":
            res.binary_changed.append(rel)
    res.same = not (res.added or res.removed or res.changed or res.binary_changed)
    head = [f"added: {r}" for r in res.added] + [f"removed: {r}" for r in res.removed]
    head += [f"changed: {r}" for r in res.changed] + [f"binary changed: {r}" for r in res.binary_changed]
    res.text = "\n".join(head + bodies)
    return res
