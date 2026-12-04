#!/usr/bin/env python3
"""Generate direct HTTPS catalogue from reviewed app source. Versioned
package bytes are immutable; increment SemVer for an update."""
import hashlib
from build_packages import ROOT, build_app

def sync(root=ROOT):
    native = root / "site" / "native"
    native.mkdir(parents=True, exist_ok=True)
    dirs = sorted(p for p in (root / "apps").iterdir() if p.is_dir())
    if not 1 <= len(dirs) <= 48:
        raise ValueError("Native catalog supports 1..48 app IDs")
    rows = ["FCAT/1"]
    packages = []
    for directory in dirs:
        info, raw = build_app(directory)
        if len(raw) > 8191:
            raise ValueError("Native FAPP payload exceeds 8191 bytes")
        filename = f"{info['id']}-v{info['version']}.app.pkg"
        digest = hashlib.sha256(raw).hexdigest()
        if "|" in info["name"]:
            raise ValueError("Invalid catalog name")
        target = native / filename
        if target.exists() and target.read_bytes() != raw:
            raise ValueError(f"Immutable package changed: {filename}; increment version")
        packages.append((target, raw, digest))
        rows.append("|".join(("CAT", info["id"], info["version"], info["name"], digest, filename)))
    catalog = ("\n".join(rows) + "\n").encode("ascii")
    if len(catalog) > 12000:
        raise ValueError("Native catalog size limit exceeded")
    for target, raw, digest in packages:
        target.write_bytes(raw)
        target.with_name(target.name + ".sha256").write_text(
            f"{digest}  {target.name}\n", encoding="ascii")
    (native / "catalog.fcat").write_bytes(catalog)
    print(f"Native catalog: {len(packages)} reviewed packages")

if __name__ == "__main__":
    sync()
