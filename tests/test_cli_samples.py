import contextlib
import io
import json
import os
import unittest

from pcc import cli
from tests.helpers import Base

# The exact findings that the sample generator plants (section 7 of the spec).
PLANTED = [
    ("PRM-002", "PC004"), ("PRM-003", "PC010"), ("PRM-003", "PC023"), ("PRM-099", "PC011"),
    ("SKL-001", "PC012"), ("SKL-001", "PC021"),
    ("SKL-002", "PC005"), ("SKL-002", "PC013"), ("SKL-002", "PC014"),
]


def snapshot(folder):
    out = {}
    for dirpath, _, names in os.walk(folder):
        for n in names:
            p = os.path.join(dirpath, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, folder)] = f.read()
    return out


class CliSampleTests(Base):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def samples(self, name="sample"):
        out = os.path.join(self.root, name)
        self.assertEqual(self.run_cli("sample-data", "--out", out)[0], 0)
        return out

    def test_exit_codes(self):
        s = self.samples()
        reg = os.path.join(s, "register.csv")
        self.assertEqual(self.run_cli("hash", os.path.join(s, "prompts", "order_status.md"))[0], 0)
        self.assertEqual(self.run_cli("hash", os.path.join(s, "none"))[0], 2)
        self.assertEqual(self.run_cli("lint", "--register", reg)[0], 1)
        self.assertEqual(self.run_cli("gate", "PRM-004", "--register", reg, "--today", "2026-12-01")[0], 0)
        self.assertEqual(self.run_cli("gate", "SKL-001", "--register", reg)[0], 1)
        self.assertEqual(self.run_cli("gate", "NOPE", "--register", reg)[0], 2)
        self.assertEqual(self.run_cli("lint", "--register", os.path.join(s, "none.csv"))[0], 2)
        self.assertEqual(self.run_cli("diff", os.path.join(s, "prompts"), os.path.join(s, "prompts"))[0], 0)
        self.assertEqual(self.run_cli("diff", os.path.join(s, "history", "PRM-002_B.md"),
                                      os.path.join(s, "prompts", "refund_reply.md"))[0], 1)
        self.assertEqual(self.run_cli("diff", os.path.join(s, "none"), s)[0], 2)

    def test_json_shape(self):
        s = self.samples()
        code, out, _ = self.run_cli("lint", "--register", os.path.join(s, "register.csv"), "--format", "json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(set(data), {"items", "findings", "summary"})
        self.assertEqual(data["items"], 6)
        self.assertEqual(set(data["findings"][0]), {"item_id", "revision", "id", "severity", "message"})
        self.assertEqual(data["summary"], {"ERROR": 5, "WARN": 4})

    def test_status_and_markdown(self):
        s = self.samples()
        reg = os.path.join(s, "register.csv")
        _, out, _ = self.run_cli("status", "--register", reg)
        self.assertIn("PRM-002 B released CHANGED", out)
        self.assertEqual(out.count("CURRENT"), 5)
        self.assertIn("| PRM-002 | B | PC004 | ERROR |", self.run_cli("lint", "--register", reg, "--format", "md")[1])

    def test_generator_is_deterministic(self):
        a, b = self.samples("one"), self.samples("two")
        self.assertEqual(snapshot(a), snapshot(b))

    def test_test_planted(self):
        s = self.samples()
        _, out, _ = self.run_cli("lint", "--register", os.path.join(s, "register.csv"), "--format", "json")
        found = [(f["item_id"], f["id"]) for f in json.loads(out)["findings"]]
        self.assertEqual(found, PLANTED)

    def test_gate_skl_001_has_two_blockers(self):
        s = self.samples()
        _, out, _ = self.run_cli("gate", "SKL-001", "--register", os.path.join(s, "register.csv"), "--format", "json")
        self.assertEqual([b["id"] for b in json.loads(out)["blockers"]], ["PC012", "PC021"])

    def test_tool_writes_no_files(self):
        s = self.samples()
        reg = os.path.join(s, "register.csv")
        before = snapshot(s)
        for argv in (("lint",), ("status",), ("gate", "PRM-004"), ("gate", "SKL-001")):
            self.run_cli(*argv, "--register", reg)
        self.run_cli("hash", s)
        self.run_cli("diff", os.path.join(s, "prompts"), os.path.join(s, "skills"))
        self.assertEqual(snapshot(s), before)


if __name__ == "__main__":
    unittest.main()
