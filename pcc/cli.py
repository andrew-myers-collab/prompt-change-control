"""Command line entry: python -m pcc <command>."""
import argparse
import datetime
import os
import sys

from pcc import report
from pcc.checks import item_status, lint
from pcc.diff import diff_paths
from pcc.gate import run_gate
from pcc.hashing import content_hash
from pcc.policy import load_policy
from pcc.register import InputError, load_approvals, load_evidence, load_register, valid_date
from pcc.sampledata import write_samples


def _common():
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--register", default="register.csv")
    p.add_argument("--approvals", help="default: approvals.csv in the register folder")
    p.add_argument("--evidence", help="default: evidence.csv in the register folder")
    p.add_argument("--policy", help="default: built-in policy")
    p.add_argument("--root", help="item paths are relative to this folder; default: the register folder")
    p.add_argument("--format", choices=("text", "json", "md"), default="text")
    return p


def _parser():
    common = _common()
    top = argparse.ArgumentParser(prog="pcc", description="Change control for prompts and skills.")
    sub = top.add_subparsers(dest="command", required=True)
    h = sub.add_parser("hash", help="print the content hash of a file or folder")
    h.add_argument("path")
    sub.add_parser("status", parents=[common], help="one line per item")
    sub.add_parser("lint", parents=[common], help="check the whole register")
    g = sub.add_parser("gate", parents=[common], help="release gate for one item")
    g.add_argument("item_id")
    g.add_argument("--today", help="YYYY-MM-DD for the suggested row; default: today")
    d = sub.add_parser("diff", help="diff two files or two folders")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--context", type=int, default=3)
    d.add_argument("--format", choices=("text", "json", "md"), default="text")
    s = sub.add_parser("sample-data", help="write synthetic sample data")
    s.add_argument("--out", required=True)
    return top


def _load(args, need_records=True):
    """Load the register and, when needed, approvals, evidence, and policy."""
    folder = os.path.dirname(os.path.abspath(args.register))
    root = args.root or folder
    items = load_register(args.register)
    if not need_records:
        return items, None, None, None, root
    approvals = load_approvals(args.approvals or os.path.join(folder, "approvals.csv"))
    evidence = load_evidence(args.evidence or os.path.join(folder, "evidence.csv"))
    return items, approvals, evidence, load_policy(args.policy), root


def _run(args):
    if args.command == "hash":
        if not os.path.exists(args.path):
            raise InputError(f"path not found: {args.path}")
        print(f"sha256:{content_hash(args.path)}  {args.path}")
        return 0
    if args.command == "sample-data":
        write_samples(args.out)
        print(f"wrote sample data to {args.out}")
        return 0
    if args.command == "diff":
        try:
            res = diff_paths(args.old, args.new, args.context)
        except FileNotFoundError as e:
            raise InputError(f"path not found: {e}")
        print(report.diff_report(res, args.old, args.new, args.format))
        return 0 if res.same else 1
    if args.command == "status":
        items, _, _, _, root = _load(args, need_records=False)
        rows = [(i.item_id, i.revision, i.status, item_status(i, root)) for i in items]
        print(report.status_report(rows, args.format))
        return 0
    items, approvals, evidence, policy, root = _load(args)
    if args.command == "lint":
        findings = lint(items, approvals, evidence, policy, root)
        print(report.lint_report(findings, len(items), args.format))
        return 1 if any(f.severity == "ERROR" for f in findings) else 0
    today = args.today or datetime.date.today().isoformat()
    if not valid_date(today):
        raise InputError("--today must be YYYY-MM-DD")
    result = run_gate(items, args.item_id, approvals, evidence, policy, root, today)
    print(report.gate_report(result, args.format))
    return 0 if result.ready else 1


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    try:
        return _run(args)
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
