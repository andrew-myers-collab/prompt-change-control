"""Shared test setup: a temp folder with one clean released prompt."""
import copy
import os
import tempfile
import unittest

from pcc import checks, hashing
from pcc.policy import DEFAULT
from pcc.register import Approval, Evidence, Item


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.write("prompts/a.md", "Hello\n")
        self.write("reports/r.txt", "report\n")
        self.sha = hashing.file_hash(os.path.join(self.root, "prompts/a.md"))
        self.policy = copy.deepcopy(DEFAULT)
        self.items = [Item("PRM-001", "Demo", "prompt", "prompts/a.md", "B", "released", "medium",
                           self.sha, "2026-05-04", "Support Lead")]
        self.approvals = [self.appr("owner", "Reviewer A", "2026-04-28"),
                          self.appr("quality", "Reviewer B", "2026-04-30")]
        self.evidence = [self.evid("2026-05-01")]

    def write(self, rel, text):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        mode, data = ("wb", text) if isinstance(text, bytes) else ("w", text)
        with open(path, mode, **({} if mode == "wb" else {"newline": "\n", "encoding": "utf-8"})) as f:
            f.write(data)
        return path

    def appr(self, role, approver, date, decision="approve", sha=None, item_id="PRM-001", rev="B"):
        return Approval(item_id, rev, sha or self.sha, role, approver, date, decision)

    def evid(self, date, result="pass", score=0.95, sha=None, report="reports/r.txt"):
        return Evidence("PRM-001", "B", sha or self.sha, "suite", result, score, date, report)

    def lint(self):
        return checks.lint(self.items, self.approvals, self.evidence, self.policy, self.root)

    def ids(self):
        return [f.id for f in self.lint()]
