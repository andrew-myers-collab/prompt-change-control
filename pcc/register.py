"""Load and validate the register, approvals, and evidence CSV files."""
import csv
import datetime
import re
from dataclasses import dataclass, fields
from typing import Optional


class InputError(Exception):
    """A bad input file or argument. The CLI maps this to exit code 2."""


KINDS = ("prompt", "skill")
STATUSES = ("draft", "in-review", "released", "obsolete")
RISKS = ("high", "medium", "low")
REV_RE = re.compile(r"^([A-Z]{1,2}|\d{1,3})$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass
class Item:
    item_id: str
    title: str
    kind: str
    path: str
    revision: str
    status: str
    risk: str
    content_sha256: str
    released_on: str
    owner_role: str


@dataclass
class Approval:
    item_id: str
    revision: str
    content_sha256: str
    role: str
    approver: str
    date: str
    decision: str


@dataclass
class Evidence:
    item_id: str
    revision: str
    content_sha256: str
    test_suite: str
    result: str
    score: Optional[float]
    run_date: str
    report_path: str


def valid_date(text):
    if not DATE_RE.match(text):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def bad_fields(item):
    """Return the names of register fields that hold a value that is not allowed."""
    bad = []
    if item.kind not in KINDS:
        bad.append("kind")
    if item.status not in STATUSES:
        bad.append("status")
    if item.risk not in RISKS:
        bad.append("risk")
    if not REV_RE.match(item.revision):
        bad.append("revision")
    if item.released_on and not valid_date(item.released_on):
        bad.append("released_on")
    if item.content_sha256 and not HASH_RE.match(item.content_sha256):
        bad.append("content_sha256")
    return bad


def _read(path, cls, label):
    """Return (line number, row dict) pairs. Raise InputError on a bad file."""
    cols = [f.name for f in fields(cls)]
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            missing = [c for c in cols if c not in (reader.fieldnames or [])]
            if missing:
                raise InputError(f"{label} {path}: missing columns {', '.join(missing)}")
            return [(n, {c: (row.get(c) or "").strip() for c in cols})
                    for n, row in enumerate(reader, 2)]
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise InputError(f"{label} {path}: {e}")


def load_register(path):
    return [Item(**row) for _, row in _read(path, Item, "register")]


def load_approvals(path):
    out = []
    for n, row in _read(path, Approval, "approvals"):
        if row["decision"] not in ("approve", "reject"):
            raise InputError(f"approvals {path} line {n}: decision must be approve or reject")
        if not valid_date(row["date"]):
            raise InputError(f"approvals {path} line {n}: date must be YYYY-MM-DD")
        row["content_sha256"] = row["content_sha256"].lower()
        out.append(Approval(**row))
    return out


def load_evidence(path):
    out = []
    for n, row in _read(path, Evidence, "evidence"):
        if row["result"] not in ("pass", "fail"):
            raise InputError(f"evidence {path} line {n}: result must be pass or fail")
        if not valid_date(row["run_date"]):
            raise InputError(f"evidence {path} line {n}: run_date must be YYYY-MM-DD")
        score = None
        if row["score"]:
            try:
                score = float(row["score"])
            except ValueError:
                raise InputError(f"evidence {path} line {n}: score is not a number")
            if not 0 <= score <= 1:
                raise InputError(f"evidence {path} line {n}: score must be 0 to 1")
        row["score"] = score
        row["content_sha256"] = row["content_sha256"].lower()
        out.append(Evidence(**row))
    return out
