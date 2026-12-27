"""Audit local video deliveries against an expected shot list."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

FIELDS = ["file", "frames", "bytes", "sha256", "approved"]


def read_plan(source):
    reader = csv.DictReader(source, strict=True)
    if reader.fieldnames != FIELDS:
        raise ValueError("expected CSV header " + ",".join(FIELDS))
    plan = []
    seen = set()
    for row in reader:
        name = row["file"]
        if (None in row or None in row.values()
                or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_. -]*\.(mp4|mov|mkv|webm)", name, re.I)
                or name.casefold() in seen
                or not re.fullmatch(r"[1-9][0-9]*", row["frames"])
                or (row["bytes"] and not re.fullmatch(r"[1-9][0-9]*", row["bytes"]))
                or (row["sha256"] and not re.fullmatch(r"[0-9a-fA-F]{64}", row["sha256"]))
                or row["approved"] not in ("yes", "no")):
            raise ValueError(f"invalid or duplicate shot at line {reader.line_num}")
        seen.add(name.casefold())
        plan.append(row)
    if not plan:
        raise ValueError("empty plan")
    return plan


def probe(path):
    result = subprocess.run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-format_whitelist", "mov,matroska,webm", "-select_streams", "v:0",
        "-count_frames", "-show_entries", "stream=nb_read_frames",
        "-of", "csv=p=0", str(path)
    ], capture_output=True, timeout=300)
    value = result.stdout.strip()
    if result.returncode or result.stderr or not value.isdigit():
        return None
    return int(value)


def inspect_clip(path, row):
    if path.is_symlink():
        return "symlink"
    try:
        before = path.stat()
    except FileNotFoundError:
        return "missing"
    if not path.is_file():
        return "not a file"
    if before.st_size == 0:
        return "empty"
    if row["bytes"] and before.st_size != int(row["bytes"]):
        return "size mismatch"
    if row["sha256"]:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != row["sha256"].lower():
            return "checksum mismatch"
    count = probe(path)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns):
        return "changed during scan"
    if count is None:
        return "decode error"
    if count != int(row["frames"]):
        return f"expected {row['frames']} frames, found {count}"
    return "ok"


def audit(root, plan):
    if not root.is_dir():
        raise ValueError("clip directory unavailable")
    reports = []
    for row in plan:
        try:
            reason = inspect_clip(root / row["file"], row)
        except FileNotFoundError:
            raise ValueError("ffprobe unavailable or file disappeared during scan") from None
        except subprocess.TimeoutExpired:
            reason = "probe timeout"
        except OSError:
            reason = "read error"
        action = "review"
        if reason == "ok":
            action = "keep"
        elif reason == "missing" and row["approved"] == "no":
            action = "retry"
        reports.append(dict(file=row["file"], action=action, reason=reason))
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", help="shot CSV or - for stdin")
    parser.add_argument("clips", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.plan == "-":
            plan = read_plan(sys.stdin)
        else:
            with open(args.plan, newline="", encoding="utf-8-sig") as source:
                plan = read_plan(source)
        reports = audit(args.clips.resolve(strict=True), plan)
    except (OSError, ValueError, csv.Error, RuntimeError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        for report in reports:
            print("{action:6}  {file}  ({reason})".format(**report))
        print(" | ".join(f"{sum(r['action'] == a for r in reports)} {a}"
                         for a in ("keep", "retry", "review")))
    return int(any(r["action"] != "keep" for r in reports))


if __name__ == "__main__":
    sys.exit(main())
