import os
import unittest

from pcc import hashing
from tests.helpers import Base


class HashingTests(Base):
    def test_crlf_and_lf_same_hash(self):
        a = self.write("x/a.txt", b"one\r\ntwo\r\n")
        b = self.write("x/b.txt", b"one\ntwo\n")
        self.assertEqual(hashing.file_hash(a), hashing.file_hash(b))

    def test_folder_hash_ignores_creation_order(self):
        for folder, order in (("f1", ("a.md", "b.md", "c/d.md")), ("f2", ("c/d.md", "b.md", "a.md"))):
            for name in order:
                self.write(f"{folder}/{name}", name)
        self.assertEqual(hashing.folder_hash(os.path.join(self.root, "f1")),
                         hashing.folder_hash(os.path.join(self.root, "f2")))

    def test_dot_files_skipped(self):
        folder = os.path.join(self.root, "f")
        self.write("f/a.md", "a")
        before = hashing.folder_hash(folder)
        self.write("f/.hidden", "x")
        self.write("f/.git/config", "x")
        self.assertEqual(before, hashing.folder_hash(folder))

    def test_pycache_skipped(self):
        folder = os.path.join(self.root, "f")
        self.write("f/a.md", "a")
        before = hashing.folder_hash(folder)
        self.write("f/__pycache__/x.pyc", b"\x00\x01")
        self.assertEqual(before, hashing.folder_hash(folder))

    def test_rename_changes_hash(self):
        self.write("f/a.md", "a")
        folder = os.path.join(self.root, "f")
        before = hashing.folder_hash(folder)
        os.rename(os.path.join(folder, "a.md"), os.path.join(folder, "b.md"))
        self.assertNotEqual(before, hashing.folder_hash(folder))

    def test_empty_folder_pc006(self):
        os.makedirs(os.path.join(self.root, "skills", "empty"))
        self.items[0].kind, self.items[0].path = "skill", "skills/empty"
        self.items[0].status = "draft"
        self.assertIn("PC006", self.ids())


if __name__ == "__main__":
    unittest.main()
