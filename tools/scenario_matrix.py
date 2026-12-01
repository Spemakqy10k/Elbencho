#!/usr/bin/env python3
"""Scenario matrix for elbencho runs: the same stack, written down once.

A benchmark number means nothing without the stack it was taken on. This module keeps the matrix of
filesystem, block layer, object store, tool and parameters in one JSON file, validates it, and gives
the CLI used by the release checklist:

    python tools/scenario_matrix.py list
    python tools/scenario_matrix.py filter --filesystem xfs --tool elbencho
    python tools/scenario_matrix.py summary

Rows are data; the helpers here only read and check them.
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence

DEFAULT_PATH = Path(__file__).with_name("scenarios.json")

FILESYSTEMS = {"xfs", "ext4", "btrfs", "zfs", "mdraid0", "nvme", "tmpfs", "lustre"}
BLOCKS = {"nvme", "vdisk-qcow2", "raid6", "ceph-rbd", "iscsi"}
TOOLS = {"elbencho", "fio", "mdtest", "ior", "warp"}
PROFILES = {"smoke", "baseline", "saturation", "cold-cache", "mixed-rw", "latency-tail", "throughput-peak"}
BLOCK_SIZES = {"4k", "16k", "64k", "1m", "4m"}


@dataclass(frozen=True)
class Scenario:
    id: str
    filesystem: str
    block: str
    tool: str
    profile: str
    threads: int
    block_size: str
    io_depth: int
    object_store: str | None = None


def load(path: Path | str = DEFAULT_PATH) -> list[Scenario]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = [Scenario(**row) for row in raw]
    # The id is the key the CLI and the report rely on. A duplicate would attribute a result to the
    # wrong stack, so it is refused here rather than overwritten later.
    seen: set[str] = set()
    for row in rows:
        if row.id in seen:
            raise ValueError(f"duplicate scenario id {row.id!r} in {Path(path).name}")
        seen.add(row.id)
    return rows


def save(rows: Sequence[Scenario], path: Path | str = DEFAULT_PATH) -> None:
    payload = [asdict(row) for row in rows]
    Path(path).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def validate(row: Scenario) -> Scenario:
    """Reject a row that cannot describe a real run. Returns the row for chaining."""
    if not row.id or any(ch.isspace() for ch in row.id):
        raise ValueError(f"scenario id must be a non-empty slug: {row.id!r}")
    if row.filesystem not in FILESYSTEMS:
        raise ValueError(f"unknown filesystem {row.filesystem!r}")
    if row.block not in BLOCKS:
        raise ValueError(f"unknown block layer {row.block!r}")
    if row.tool not in TOOLS:
        raise ValueError(f"unknown tool {row.tool!r}")
    if row.profile not in PROFILES:
        raise ValueError(f"unknown profile {row.profile!r}")
    if row.block_size not in BLOCK_SIZES:
        raise ValueError(f"unknown block size {row.block_size!r}")
    if row.threads < 1:
        raise ValueError("threads must be >= 1")
    if row.io_depth < 1:
        raise ValueError("io depth must be >= 1")
    return row


def filter_rows(rows, **want):
    return [r for r in rows if all(getattr(r, k) == v for k, v in want.items())]


def summary(rows):
    from collections import Counter
    return {"total": len(rows), "filesystems": dict(Counter(r.filesystem for r in rows)),
            "tools": dict(Counter(r.tool for r in rows)),
            "mean_threads": round(sum(r.threads for r in rows) / len(rows), 1) if rows else 0}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("summary")
    f = sub.add_parser("filter")
    for name in ("filesystem", "block", "tool", "profile"):
        f.add_argument(f"--{name}")
    args = ap.parse_args(argv)
    rows = load()
    if args.cmd == "summary":
        print(json.dumps(summary(rows), indent=2))
    elif args.cmd == "filter":
        want = {k: v for k, v in vars(args).items() if k in ("filesystem", "block", "tool", "profile") and v}
        for r in filter_rows(rows, **want):
            print(r.id)
    else:
        for r in rows:
            print(r.id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
