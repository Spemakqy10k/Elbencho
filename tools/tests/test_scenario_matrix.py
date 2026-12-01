import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scenario_matrix import Scenario, load, save, validate  # noqa: E402


def row(**kw):
    base = dict(id="xfs-nvme-elbencho-baseline", filesystem="xfs", block="nvme", tool="elbencho",
                profile="baseline", threads=16, block_size="1m", io_depth=32)
    base.update(kw)
    return Scenario(**base)


class ValidationTests(unittest.TestCase):
    def test_accepts_a_real_row(self):
        self.assertEqual(validate(row()).id, "xfs-nvme-elbencho-baseline")

    def test_rejects_unknown_filesystem(self):
        with self.assertRaises(ValueError):
            validate(row(filesystem="reiserfs"))

    def test_rejects_zero_threads(self):
        with self.assertRaises(ValueError):
            validate(row(threads=0))

    def test_rejects_spaces_in_id(self):
        with self.assertRaises(ValueError):
            validate(row(id="xfs nvme"))


class RoundTripTests(unittest.TestCase):
    def test_save_and_load(self):
        import tempfile
        rows = [row(), row(id="btrfs-iscsi-fio-smoke", filesystem="btrfs", tool="fio", profile="smoke")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scenarios.json"
            save(rows, path)
            self.assertEqual(load(path), rows)


if __name__ == "__main__":
    unittest.main()

class FilterTests(unittest.TestCase):
    def test_filter_by_filesystem(self):
        rows = [row(), row(id="btrfs-nvme-fio-smoke", filesystem="btrfs", tool="fio", profile="smoke")]
        from scenario_matrix import filter_rows
        self.assertEqual([r.id for r in filter_rows(rows, filesystem="btrfs")], ["btrfs-nvme-fio-smoke"])

class SummaryTests(unittest.TestCase):
    def test_summary_counts(self):
        from scenario_matrix import summary
        s = summary([row(), row(id="zfs-nvme-fio-smoke", filesystem="zfs", tool="fio", profile="smoke")])
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["filesystems"]["xfs"], 1)

class DuplicateIdTests(unittest.TestCase):
    def test_load_rejects_duplicate_ids(self):
        import json as _json
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scenarios.json"
            row = {"id": "xfs-nvme-elbencho-baseline", "filesystem": "xfs", "block": "nvme",
                   "tool": "elbencho", "profile": "baseline", "threads": 16,
                   "block_size": "1m", "io_depth": 32, "object_store": None}
            path.write_text(_json.dumps([row, row]), encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                load(path)
            self.assertIn("duplicate scenario id", str(ctx.exception))
