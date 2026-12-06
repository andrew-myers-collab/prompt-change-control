"""Lint checks over the register, approvals, and evidence."""
import os
from collections import defaultdict
from dataclasses import dataclass

from pcc.hashing import content_hash, folder_files, normalize
from pcc.register import bad_fields


@dataclass(frozen=True)
class Finding:
    item_id: str
    revision: str
    id: str
    severity: str
    message: str


def item_path(item, root):
    return os.path.join(root, item.path)


def current_hash(item, root):
    """Return the hex hash of the item content now, or None when the path is missing."""
    if not item.path or not os.path.exists(item_path(item, root)):
        return None
    return content_hash(item_path(item, root))


def item_status(item, root, cur=None):
    """Return CURRENT, CHANGED, or MISSING (rule 3)."""
    cur = cur or current_hash(item, root)
    if cur is None:
        return "MISSING"
    if item.content_sha256 and item.content_sha256 != cur:
        return "CHANGED"
    return "CURRENT"


def latest_approvals(approvals, item_id, revision, sha):
    """Return the latest decision per role, for rows that match item, revision, and hash."""
    best = {}
    for a in approvals:
        if (a.item_id, a.revision, a.content_sha256) == (item_id, revision, sha):
            old = best.get(a.role)
            if old is None or a.date >= old.date:  # a tie goes to the later row
                best[a.role] = a
    return best


def latest_evidence(evidence, item_id, revision, sha):
    best = None
    for e in evidence:
        if (e.item_id, e.revision, e.content_sha256) == (item_id, revision, sha):
            if best is None or e.run_date >= best.run_date:
                best = e
    return best


def release_problems(item, sha, policy, approvals, evidence):
    """Return (id, message) for PC010, PC012, PC013, PC020, PC021 on one content hash."""
    out = []
    roles = policy["required_roles"][item.risk]
    latest = latest_approvals(approvals, item.item_id, item.revision, sha)
    for role in roles:
        a = latest.get(role)
        if a is None:
            out.append(("PC010", f'missing approval for role "{role}"'))
        elif a.decision == "reject":
            out.append(("PC012", f'role "{role}": latest decision is reject ({a.date})'))
    if policy["evidence_required"][item.risk]:
        ev = latest_evidence(evidence, item.item_id, item.revision, sha)
        if ev is None:
            out.append(("PC020", "no test evidence for this content"))
        elif ev.result == "fail":
            out.append(("PC021", f"latest evidence result is fail ({ev.run_date})"))
        elif ev.score is not None and ev.score < policy["min_score"]:
            out.append(("PC021", f"evidence score {ev.score:.2f} is below {policy['min_score']:.2f}"))
    if policy["separation_of_duties"]:
        by_person = defaultdict(list)
        for role in roles:
            a = latest.get(role)
            if a and a.decision == "approve":
                by_person[a.approver].append(role)
        for person, held in by_person.items():
            if len(held) > 1:
                out.append(("PC013", f'approver "{person}" gives the latest approval for roles {", ".join(held)}'))
    return out


def _skill_front_matter_ok(skill_md):
    """Return True when SKILL.md has front matter with name and description."""
    try:
        with open(skill_md, "rb") as f:
            text = normalize(f.read()).decode("utf-8", errors="replace")
    except OSError:
        return False
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return False
    keys = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return bool(keys.get("name")) and bool(keys.get("description"))
        if ":" in line:
            key, _, value = line.partition(":")
            keys[key.strip()] = value.strip()
    return False  # no closing line


def lint(items, approvals, evidence, policy, root):
    """Run all checks over all items. Return a sorted list of findings."""
    out = []

    def add(item, fid, severity, message):
        out.append(Finding(item.item_id, item.revision, fid, severity, message))

    seen = set()
    hashes = {}
    for item in items:
        if item.item_id in seen:
            add(item, "PC001", "ERROR", "duplicate item_id")
        seen.add(item.item_id)
        bad = bad_fields(item)
        for name in bad:
            add(item, "PC003", "ERROR", f'field "{name}" has a value that is not allowed')
        cur = current_hash(item, root)
        hashes[id(item)] = cur
        if cur is None:
            add(item, "PC002", "ERROR", f'path "{item.path}" does not exist')
        elif os.path.isdir(item_path(item, root)):
            if not folder_files(item_path(item, root)):
                add(item, "PC006", "ERROR", "skill folder is empty")
            elif item.kind == "skill" and not _skill_front_matter_ok(os.path.join(item_path(item, root), "SKILL.md")):
                add(item, "PC005", "WARN", "SKILL.md is missing or has no front matter with name and description")

        sha = item.content_sha256
        valid = "content_sha256" not in bad and "risk" not in bad
        if item.status == "released":
            if not sha or not item.released_on:
                add(item, "PC007", "ERROR", "released item has no content_sha256 or no released_on")
            if sha and cur and sha != cur:
                add(item, "PC004", "ERROR",
                    f"content changed after release (sha256:{cur[:12]}..  register sha256:{sha[:12]}..)")
            if sha and valid:
                _released_checks(item, policy, approvals, evidence, root, add)
        elif item.status == "in-review" and cur and "risk" not in bad:
            # A rejection or a failed test on an item in review is a known blocker.
            for fid, message in release_problems(item, cur, policy, approvals, evidence):
                if fid in ("PC012", "PC021"):
                    add(item, fid, "ERROR", message)

    groups = defaultdict(list)
    for item in items:
        if hashes[id(item)]:
            groups[hashes[id(item)]].append(item)
    for group in groups.values():
        for item in group[1:]:
            add(item, "PC030", "WARN", f"same content as {group[0].item_id}")

    _stale_records(items, approvals, evidence, hashes, out)
    out.sort(key=lambda f: (f.item_id, f.id, f.revision, f.message))
    return out


def _released_checks(item, policy, approvals, evidence, root, add):
    sha = item.content_sha256
    for fid, message in release_problems(item, sha, policy, approvals, evidence):
        add(item, fid, "WARN" if fid == "PC013" else "ERROR", message)
    if not item.released_on:
        return
    latest = latest_approvals(approvals, item.item_id, item.revision, sha)
    for role in policy["required_roles"][item.risk]:
        a = latest.get(role)
        if a and a.decision == "approve" and a.date > item.released_on:
            add(item, "PC014", "ERROR",
                f'approval for role "{role}" by {a.approver} is dated {a.date}, after release {item.released_on}')
    ev = latest_evidence(evidence, item.item_id, item.revision, sha)
    if ev:
        if ev.run_date > item.released_on:
            add(item, "PC022", "WARN", f"evidence is dated {ev.run_date}, after release {item.released_on}")
        if ev.report_path and not os.path.exists(os.path.join(root, ev.report_path)):
            add(item, "PC023", "WARN", f'evidence report "{ev.report_path}" does not exist')


def _stale_records(items, approvals, evidence, hashes, out):
    known = defaultdict(set)  # (item_id, revision) -> hashes that match
    for item in items:
        known[(item.item_id, item.revision)].update(h for h in (item.content_sha256, hashes[id(item)]) if h)
    for kind, rows in (("approval", approvals), ("evidence", evidence)):
        for r in rows:
            if r.content_sha256 not in known.get((r.item_id, r.revision), ()):
                out.append(Finding(r.item_id, r.revision, "PC011", "WARN",
                                   f"{kind} record matches no register row or current content"))
