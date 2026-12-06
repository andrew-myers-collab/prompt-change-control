"""Demo: write the samples to a temp folder, then run lint, two gates, and one diff."""
import os
import tempfile
from collections import Counter

from pcc.checks import item_status, lint
from pcc.diff import diff_paths
from pcc.gate import run_gate
from pcc.policy import load_policy
from pcc.register import load_approvals, load_evidence, load_register
from pcc.report import finding_line
from pcc.sampledata import write_samples


def main():
    with tempfile.TemporaryDirectory() as root:
        write_samples(root)
        items = load_register(os.path.join(root, "register.csv"))
        approvals = load_approvals(os.path.join(root, "approvals.csv"))
        evidence = load_evidence(os.path.join(root, "evidence.csv"))
        policy = load_policy(os.path.join(root, "policy.json"))

        states = Counter(item_status(i, root) for i in items)
        print(f"Register: {len(items)} items  (CURRENT {states['CURRENT']}, "
              f"CHANGED {states['CHANGED']}, MISSING {states['MISSING']})")
        findings = lint(items, approvals, evidence, policy, root)
        for f in findings:
            print(finding_line(f))
        errors = sum(f.severity == "ERROR" for f in findings)
        print(f"lint: {errors} ERROR, {len(findings) - errors} WARN")

        ready = run_gate(items, "PRM-004", approvals, evidence, policy, root, "2026-12-01")
        print(f"gate PRM-004: {'READY' if ready.ready else 'BLOCKED'}  (sha256:{ready.sha})")
        blocked = run_gate(items, "SKL-001", approvals, evidence, policy, root, "2026-12-01")
        print(f"gate SKL-001: {'READY' if blocked.ready else 'BLOCKED'}")
        for fid, message in blocked.blockers:
            print(f"  {fid} {message}")

        old, new = "history/PRM-002_B.md", "prompts/refund_reply.md"
        res = diff_paths(os.path.join(root, old), os.path.join(root, new))
        print(f"diff {old} {new}: {res.lines_changed} lines changed")


if __name__ == "__main__":
    main()
