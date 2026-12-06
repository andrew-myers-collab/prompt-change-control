import os
import unittest

from pcc.diff import diff_paths
from tests.helpers import Base


class DiffTests(Base):
    def p(self, rel):
        return os.path.join(self.root, *rel.split("/"))

    def test_same_files(self):
        self.write("a.md", "x\ny\n")
        self.write("b.md", "x\ny\n")
        self.assertTrue(diff_paths(self.p("a.md"), self.p("b.md")).same)

    def test_changed_line(self):
        self.write("a.md", "x\ny\nz\n")
        self.write("b.md", "x\nQ\nz\n")
        res = diff_paths(self.p("a.md"), self.p("b.md"))
        self.assertFalse(res.same)
        self.assertEqual(res.lines_changed, 2)
        self.assertIn("-y", res.text.split("\n"))
        self.assertIn("+Q", res.text.split("\n"))

    def test_folder_added_removed_changed(self):
        self.write("o/keep.md", "k\n")
        self.write("o/gone.md", "g\n")
        self.write("o/edit.md", "1\n")
        self.write("n/keep.md", "k\n")
        self.write("n/new.md", "n\n")
        self.write("n/edit.md", "2\n")
        res = diff_paths(self.p("o"), self.p("n"))
        self.assertEqual((res.added, res.removed, res.changed), (["new.md"], ["gone.md"], ["edit.md"]))
        self.assertIn("--- a/edit.md", res.text)

    def test_binary_file(self):
        self.write("o/img.bin", b"\xff\xfe\x00\x01")
        self.write("n/img.bin", b"\xff\xfe\x00\x02")
        res = diff_paths(self.p("o"), self.p("n"))
        self.assertEqual(res.binary_changed, ["img.bin"])
        self.assertIn("binary changed: img.bin", res.text)

    def test_crlf_is_not_a_change(self):
        self.write("a.md", b"x\r\ny\r\n")
        self.write("b.md", b"x\ny\n")
        self.assertTrue(diff_paths(self.p("a.md"), self.p("b.md")).same)

    def test_missing_path_raises(self):
        with self.assertRaises(FileNotFoundError):
            diff_paths(self.p("none"), self.p("none2"))


if __name__ == "__main__":
    unittest.main()
