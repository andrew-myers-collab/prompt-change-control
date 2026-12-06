import copy
import json
import os
import unittest

from pcc import cli
from pcc.policy import DEFAULT, load_policy
from pcc.register import InputError, bad_fields, load_register
from tests.helpers import Base

HEADER = "item_id,title,kind,path,revision,status,risk,content_sha256,released_on,owner_role\n"


class RegisterPolicyTests(Base):
    def test_parse_register(self):
        path = self.write("register.csv", HEADER + "PRM-001,Demo,prompt,prompts/a.md,B,draft,low,,,Lead\n")
        items = load_register(path)
        self.assertEqual(len(items), 1)
        self.assertEqual((items[0].item_id, items[0].kind, items[0].owner_role), ("PRM-001", "prompt", "Lead"))

    def test_missing_column_is_input_error(self):
        path = self.write("register.csv", "item_id,title\nPRM-001,Demo\n")
        with self.assertRaises(InputError):
            load_register(path)

    def test_pc001_duplicate_id(self):
        self.items.append(copy.deepcopy(self.items[0]))
        self.assertIn("PC001", self.ids())

    def test_pc003_per_field(self):
        cases = {"kind": "doc", "status": "live", "risk": "extreme", "revision": "b2",
                 "released_on": "2026-13-01", "content_sha256": "xyz"}
        base = self.items[0]
        for field, value in cases.items():
            with self.subTest(field=field):
                item = copy.deepcopy(base)
                setattr(item, field, value)
                self.assertEqual(bad_fields(item), [field])
                self.items = [item]
                self.assertIn("PC003", self.ids())

    def test_pc007_released_without_hash_or_date(self):
        self.items[0].content_sha256 = ""
        self.assertIn("PC007", self.ids())
        self.items[0].content_sha256, self.items[0].released_on = self.sha, ""
        self.assertIn("PC007", self.ids())

    def test_default_policy(self):
        self.assertEqual(load_policy(), DEFAULT)
        self.assertEqual(DEFAULT["required_roles"]["high"], ["owner", "quality", "security"])

    def test_policy_file_merges_over_default(self):
        path = self.write("p.json", json.dumps({"min_score": 0.5}))
        policy = load_policy(path)
        self.assertEqual(policy["min_score"], 0.5)
        self.assertEqual(policy["required_roles"], DEFAULT["required_roles"])

    def test_bad_policy_json_exits_2(self):
        path = self.write("bad.json", "{not json")
        reg = self.write("register.csv", HEADER)
        self.write("approvals.csv", "item_id,revision,content_sha256,role,approver,date,decision\n")
        self.write("evidence.csv", "item_id,revision,content_sha256,test_suite,result,score,run_date,report_path\n")
        self.assertEqual(cli.main(["lint", "--register", reg, "--policy", path]), 2)
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
