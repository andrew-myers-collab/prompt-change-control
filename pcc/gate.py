"""Release gate for one item (rule 6). The gate never writes the register."""
import csv
import io
from dataclasses import dataclass, field, fields

from pcc.checks import current_hash, release_problems
from pcc.register import InputError, Item, RISKS


@dataclass
class GateResult:
    item_id: str
    revision: str
    ready: bool
    sha: str  # hex hash that was checked, or None when the path is missing
    blockers: list = field(default_factory=list)  # (id, message) pairs
    row: str = ""  # suggested register row, set only when READY


def suggested_row(item, sha, today):
    """Return the register row as CSV text with status released."""
    values = {f.name: getattr(item, f.name) for f in fields(Item)}
    values.update(status="released", content_sha256=sha, released_on=today)
    buf = io.StringIO()
    csv.writer(buf, lineterminator="").writerow(values.values())
    return buf.getvalue()


def run_gate(items, item_id, approvals, evidence, policy, root, today):
    matches = [i for i in items if i.item_id == item_id]
    if not matches:
        raise InputError(f"unknown item {item_id}")
    item = matches[0]
    blockers = []
    if item.status == "obsolete":
        blockers.append(("PC031", "item is obsolete"))
    sha = current_hash(item, root)
    if sha is None:
        blockers.append(("PC002", f'path "{item.path}" does not exist'))
    else:
        if item.risk not in RISKS:
            raise InputError(f"{item_id}: risk {item.risk!r} is not allowed")
        blockers.extend(release_problems(item, sha, policy, approvals, evidence))
    blockers.sort(key=lambda b: b[0])
    ready = not blockers
    row = suggested_row(item, sha, today) if ready else ""
    return GateResult(item.item_id, item.revision, ready, sha, blockers, row)
