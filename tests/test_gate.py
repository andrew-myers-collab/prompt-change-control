import unittest

from pcc.gate import run_gate
from pcc.register import InputError
from tests.helpers import Base


class GateTests(Base):
    def gate(self, today="2026-12-01"):
        self.items[0].status = "in-review"
        return run_gate(self.items, "PRM-001", self.approvals, self.evidence, self.policy, self.root, today)

    def blockers(self):
        return [b[0] for b in self.gate().blockers]

    def test_ready(self):
        g = self.gate()
        self.assertTrue(g.ready)
        self.assertEqual(g.blockers, [])
        self.assertEqual(g.sha, self.sha)

    def test_obsolete_and_missing_path(self):
        self.items[0].status = "obsolete"
        g = run_gate(self.items, "PRM-001", self.approvals, self.evidence, self.policy, self.root, "2026-12-01")
        self.assertEqual([b[0] for b in g.blockers], ["PC031"])
        self.items[0].path = "none.md"
        self.items[0].status = "in-review"
        self.assertEqual(self.blockers(), ["PC002"])

    def test_missing_and_rejected_approval(self):
        self.approvals = self.approvals[:1]
        self.assertEqual(self.blockers(), ["PC010"])
        self.approvals.append(self.appr("quality", "Reviewer B", "2026-05-02", decision="reject"))
        self.assertEqual(self.blockers(), ["PC012"])

    def test_evidence_blockers(self):
        self.evidence = []
        self.assertEqual(self.blockers(), ["PC020"])
        self.evidence = [self.evid("2026-05-01", score=0.82)]
        self.assertEqual(self.blockers(), ["PC021"])

    def test_separation_of_duties_blocks(self):
        self.approvals[1] = self.appr("quality", "Reviewer A", "2026-04-30")
        self.assertEqual(self.blockers(), ["PC013"])

    def test_latest_decision_with_two_dates(self):
        self.approvals.append(self.appr("quality", "Reviewer B", "2026-04-20", decision="reject"))
        self.assertTrue(self.gate().ready)  # the older reject does not count
        self.approvals.append(self.appr("quality", "Reviewer B", "2026-05-20", decision="reject"))
        self.assertEqual(self.blockers(), ["PC012"])

    def test_approval_for_another_hash_ignored(self):
        self.approvals = [self.appr("owner", "Reviewer A", "2026-04-28"),
                          self.appr("quality", "Reviewer B", "2026-04-30", sha="1" * 64)]
        self.assertEqual(self.blockers(), ["PC010"])

    def test_suggested_row_text(self):
        g = self.gate(today="2026-12-01")
        self.assertEqual(g.row, f"PRM-001,Demo,prompt,prompts/a.md,B,released,medium,{self.sha},2026-12-01,Support Lead")

    def test_unknown_item(self):
        with self.assertRaises(InputError):
            run_gate(self.items, "NOPE", self.approvals, self.evidence, self.policy, self.root, "2026-12-01")


if __name__ == "__main__":
    unittest.main()
