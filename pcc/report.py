"""Text, JSON, and Markdown output."""
import json
from dataclasses import asdict


def _counts(findings):
    return {"ERROR": sum(f.severity == "ERROR" for f in findings),
            "WARN": sum(f.severity == "WARN" for f in findings)}


def _cell(text):
    return str(text).replace("|", "\\|")


def finding_line(f):
    return f"{f.item_id} rev {f.revision}  {f.id} {f.severity}  {f.message}"


def lint_report(findings, n_items, fmt):
    findings = sorted(findings, key=lambda f: (f.item_id, f.id, f.revision, f.message))
    counts = _counts(findings)
    summary = f"lint: {counts['ERROR']} ERROR, {counts['WARN']} WARN"
    if fmt == "json":
        return json.dumps({"items": n_items, "findings": [asdict(f) for f in findings],
                           "summary": counts}, indent=2)
    if fmt == "md":
        rows = ["| Item | Rev | ID | Severity | Message |", "|---|---|---|---|---|"]
        rows += [f"| {_cell(f.item_id)} | {_cell(f.revision)} | {f.id} | {f.severity} | {_cell(f.message)} |"
                 for f in findings]
        return "\n".join(rows + ["", f"**{summary}** ({n_items} items)"])
    return "\n".join([finding_line(f) for f in findings] + [summary])


def status_report(rows, fmt):
    """rows: list of (item_id, revision, status, state)."""
    if fmt == "json":
        keys = ("item_id", "revision", "status", "state")
        return json.dumps([dict(zip(keys, r)) for r in rows], indent=2)
    if fmt == "md":
        out = ["| Item | Rev | Status | State |", "|---|---|---|---|"]
        return "\n".join(out + [f"| {' | '.join(_cell(c) for c in r)} |" for r in rows])
    return "\n".join(" ".join(r) for r in rows)


def gate_report(g, fmt):
    state = "READY" if g.ready else "BLOCKED"
    shown = f"sha256:{g.sha}" if g.sha else None
    if fmt == "json":
        return json.dumps({"item_id": g.item_id, "revision": g.revision, "state": state,
                           "sha256": shown,
                           "blockers": [{"id": i, "message": m} for i, m in g.blockers],
                           "suggested_row": g.row or None}, indent=2)
    if fmt == "md":
        out = [f"**gate {g.item_id}: {state}**" + (f" (`{shown}`)" if shown else "")]
        out += [f"- {i}: {m}" for i, m in g.blockers]
        if g.row:
            out += ["", "Suggested register row:", "", f"    {g.row}"]
        return "\n".join(out)
    if g.ready:
        return f"gate {g.item_id}: READY  ({shown})\nsuggested register row (columns as in register.csv):\n{g.row}"
    out = [f"gate {g.item_id}: BLOCKED"] + [f"  {i} {m}" for i, m in g.blockers]
    if shown:
        out.append(f"checked {shown}")
    return "\n".join(out)


def diff_report(res, old, new, fmt):
    if fmt == "json":
        return json.dumps({"same": res.same, "added": res.added, "removed": res.removed,
                           "changed": res.changed, "binary_changed": res.binary_changed,
                           "lines_changed": res.lines_changed, "diff": res.text}, indent=2)
    if res.same:
        return f"same: {old} {new}"
    if fmt == "md":
        return f"```diff\n{res.text}\n```"
    return res.text
