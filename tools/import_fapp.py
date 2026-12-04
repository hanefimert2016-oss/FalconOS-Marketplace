#!/usr/bin/env python3
"""Import an exported FAPP/1 into reviewable app source. No execution,
network request or upload. Submit generated source in a pull request."""
import argparse
import json
from pathlib import Path
import tempfile
from build_packages import ROOT, ID_RE, build_app

def import_package(package, root=ROOT, replace=False):
    raw = Path(package).read_bytes()
    if not 70 <= len(raw) <= 8191:
        raise ValueError("Invalid FAPP package size")
    header, sep, script = raw.decode("ascii").partition("\n\n")
    rows = header.split("\n")
    fields = ("id", "name", "version", "summary")
    if not sep or len(rows) != 5 or rows[0] != "FAPP/1":
        raise ValueError("Invalid FAPP manifest")
    metadata = {}
    for key, row in zip(fields, rows[1:]):
        if not row.startswith(key + "="):
            raise ValueError(f"Missing {key}")
        metadata[key] = row[len(key)+1:]
    if not ID_RE.fullmatch(metadata["id"]):
        raise ValueError("Unsafe app ID")
    manifest = json.dumps(metadata, indent=2) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp) / metadata["id"]
        candidate.mkdir()
        (candidate / "manifest.json").write_text(manifest, encoding="ascii")
        (candidate / "main.fsh").write_text(script, encoding="ascii")
        _, checked = build_app(candidate)
        if checked != raw:
            raise ValueError("Noncanonical FAPP/1")
    target = root / "apps" / metadata["id"]
    if target.exists() and not replace:
        raise FileExistsError(f"{target} already exists; use --update")
    if target.exists():
        old = json.loads((target / "manifest.json").read_text())
        if old["version"] == metadata["version"]:
            raise ValueError("Increment version before importing an update")
    target.mkdir(parents=True, exist_ok=True)
    (target / "manifest.json").write_text(manifest, encoding="ascii")
    (target / "main.fsh").write_text(script, encoding="ascii")
    return target

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("package", type=Path)
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    print("Imported:", import_package(args.package, replace=args.update))
    print("Run: python3 tools/sync_native.py && python3 -m unittest discover -s tests -v")
    print("Review source, commit to your fork and submit a pull request. Not published yet.")
