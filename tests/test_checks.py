import dataclasses
import os
import unittest

from tests.helpers import Base


class CheckTests(Base):
    def test_clean_item_has_no_findings(self):
        self.assertEqual(self.lint(), [])

    def test_pc002_missing_path(self):
        self.items[0].path = "prompts/gone.md"
        self.assertIn("PC002", self.ids())

    def test_pc004_changed_after_release(self):
        self.write("prompts/a.md", "Changed\n")
        self.assertIn("PC004", self.ids())

    def test_pc005_skill_front_matter(self):
        item = self.items[0]
        item.kind, item.path, item.status = "skill", "skills/s", "draft"
        self.write("skills/s/SKILL.md", "---\nname: s\ndescription: does a thing\n---\nBody\n")
        self.assertNotIn("PC005", self.ids())
        self.write("skills/s/SKILL.md", "---\nname: s\n---\nBody\n")
        self.assertIn("PC005", self.ids())
        os.remove(os.path.join(self.root, "skills/s/SKILL.md"))
        self.write("skills/s/other.md", "x")
        self.assertIn("PC005", self.ids())

    def test_pc010_missing_approval(self):
        self.approvals = self.approvals[:1]
        self.assertEqual(self.ids(), ["PC010"])

    def test_pc011_stale_record(self):
        self.approvals.append(self.appr("owner", "Reviewer A", "2026-04-01", item_id="PRM-099"))
        self.evidence.append(dataclasses.replace(self.evidence[0], content_sha256="0" * 64))
        self.assertEqual(self.ids(), ["PC011", "PC011"])

    def test_pc012_latest_reject(self):
        self.approvals.append(self.appr("quality", "Reviewer B", "2026-05-02", decision="reject"))
        self.assertEqual(self.ids(), ["PC012"])

    def test_pc013_separation_of_duties(self):
        self.approvals[1] = self.appr("quality", "Reviewer A", "2026-04-30")
        findings = self.lint()
        self.assertEqual([(f.id, f.severity) for f in findings], [("PC013", "WARN")])
        self.policy["separation_of_duties"] = False
        self.assertEqual(self.lint(), [])

    def test_pc014_approval_after_release(self):
        self.approvals[1] = self.appr("quality", "Reviewer B", "2026-05-05")
        self.assertEqual(self.ids(), ["PC014"])

    def test_pc020_no_evidence(self):
        self.evidence = []
        self.assertEqual(self.ids(), ["PC020"])

    def test_pc021_low_score_or_fail(self):
        self.evidence = [self.evid("2026-05-01", score=0.5)]
        self.assertEqual(self.ids(), ["PC021"])
        self.evidence = [self.evid("2026-05-01", result="fail", score=None)]
        self.assertEqual(self.ids(), ["PC021"])

    def test_pc022_evidence_after_release(self):
        self.evidence = [self.evid("2026-05-09")]
        self.assertEqual(self.ids(), ["PC022"])

    def test_pc023_report_missing(self):
        self.evidence = [self.evid("2026-05-01", report="reports/none.txt")]
        self.assertEqual(self.ids(), ["PC023"])
        self.evidence = [self.evid("2026-05-01", report="")]
        self.assertEqual(self.ids(), [])

    def test_pc030_same_content_two_ids(self):
        other = dataclasses.replace(self.items[0], item_id="PRM-002", status="draft", content_sha256="",
                                    released_on="")
        self.items.append(other)
        self.assertEqual(self.ids(), ["PC030"])

    def test_findings_sorted_by_item_then_id(self):
        self.items.append(dataclasses.replace(self.items[0], item_id="PRM-000", path="gone.md"))
        self.approvals = []
        keys = [(f.item_id, f.id) for f in self.lint()]
        self.assertEqual(keys, sorted(keys))


if __name__ == "__main__":
    unittest.main()
