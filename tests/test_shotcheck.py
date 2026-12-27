import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shotcheck import audit, read_plan
from examples.demo import render

HEADER = "file,frames,bytes,sha256,approved\n"


def plan(rows="a.mp4,24,,,no"):
    return read_plan(io.StringIO(HEADER + rows))


class TestAudit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.clip = self.root / "a.mp4"

    def test_bad_inputs(self):
        for rows in ("", "../a.mp4,24,,,no", "a.mp4,0,,,no", "a.mp4,24,,,",
                     "a.mp4,24,,bad,no", "a.mp4,24,,,no\nA.mp4,24,,,yes"):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                plan(rows)

    def test_missing(self):
        result = audit(self.root, plan("a.mp4,24,,,yes\nb.mp4,24,,,no"))
        self.assertEqual([x["action"] for x in result], ["review", "retry"])

    def test_symlink(self):
        self.clip.symlink_to(self.root / "missing")
        self.assertEqual(audit(self.root, plan())[0]["reason"], "symlink")

    def test_incomplete(self):
        self.clip.touch()
        self.assertEqual(audit(self.root, plan())[0]["reason"], "empty")
        self.clip.write_bytes(b"bad")
        for row, reason in [("a.mp4,24,5,,no", "size mismatch"),
                            ("a.mp4,24,3," + "0"*64 + ",yes", "checksum mismatch"),
                            ("a.mp4,24,,,no", "decode error")]:
            result = audit(self.root, plan(row))[0]
            self.assertEqual((result["action"], result["reason"]), ("review", reason))

    def test_change_during_scan(self):
        self.clip.write_bytes(b"partial")
        with patch("shotcheck.probe", side_effect=lambda p: p.write_bytes(b"x"*24)):
            self.assertEqual(audit(self.root, plan())[0]["reason"], "changed during scan")

    def test_repeatable(self):
        render(self.root, "a.mp4", 24)
        data = self.clip.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        rows = plan(f"a.mp4,24,{len(data)},{digest},yes")
        for _ in range(2):
            self.assertEqual(audit(self.root, rows)[0]["action"], "keep")
        self.assertEqual(self.clip.read_bytes(), data)
        self.assertEqual(audit(self.root, plan("a.mp4,25,,,no"))[0]["action"], "review")
