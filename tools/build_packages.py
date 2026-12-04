#!/usr/bin/env python3
"""Deterministic FAPP/1 packager, using only Python's standard library."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MAX_SIZE = 8191
ID_RE = re.compile(r"[a-z][a-z0-9-]{1,31}\Z")
VER_RE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?\Z")
ALLOWED = {"echo", "date", "uname", "uptime", "whoami", "pwd", "ls", "help", "cal", "hwinfo", "free", "df", "clear", "doctor", "isostudio", "storagecenter", "themecreator", "codedium", "update", "ver", "version", "lscpu", "ssdinfo", "vmdinfo", "batteryinfo", "hdainfo", "audioinfo", "netcards", "lspci"}
MAX_BYTES = 8191
APP_ID = re.compile(r"[a-z][a-z0-9-]{1,31}\Z")
NAME = re.compile(r"[A-Za-z0-9 .,:!?+/_()\-]{2,75}\Z")
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?\Z")

SDK_BINARY = {"let", "add", "sub", "mul", "div", "mod", "min", "max"}
SDK_UNARY = {"abs", "neg", "inc", "dec"}
SDK_MUTATION = SDK_BINARY | SDK_UNARY | {"clamp", "swap"}
SDK_COMPARE = {"eq", "ne", "lt", "le", "gt", "ge"}
SDK_NAME = re.compile(r"[a-z][a-z0-9_]{0,15}\Z")

def sdk_integer(value):
    return bool(re.fullmatch(r"-?[0-9]+", value)) and -2147483648 <= int(value) <= 2147483647

def sdk_operand(value):
    return sdk_integer(value) or (value.startswith("@") and bool(SDK_NAME.fullmatch(value[1:])))

def sdk_simple(words):
    if not words:
        return False
    cmd = words[0]
    if cmd in SDK_BINARY:
        return len(words) == 3 and bool(SDK_NAME.fullmatch(words[1])) and sdk_operand(words[2])
    if cmd in SDK_UNARY or cmd == "unsetvar":
        return len(words) == 2 and bool(SDK_NAME.fullmatch(words[1]))
    if cmd == "clamp":
        return len(words) == 4 and bool(SDK_NAME.fullmatch(words[1])) and sdk_operand(words[2]) and sdk_operand(words[3])
    if cmd == "swap":
        return len(words) == 3 and bool(SDK_NAME.fullmatch(words[1])) and bool(SDK_NAME.fullmatch(words[2]))
    if cmd == "show":
        return len(words) == 2 and sdk_operand(words[1])
    if cmd in {"textshow", "textclear"}:
        return len(words) == 2 and bool(SDK_NAME.fullmatch(words[1]))
    if cmd == "textlen":
        return len(words) == 3 and all(SDK_NAME.fullmatch(x) for x in words[1:])
    return cmd in {"vars", "resetvars", "sdkhelp"} and len(words) == 1

def command_allowed(line):
    if not line or len(line) > 180 or any(ord(c) < 32 or ord(c) > 126 or c in ';|<>$\\\x60&' for c in line):
        return False
    words = re.split(r" +", line.rstrip(" "))
    cmd = words[0]
    if cmd == "repeat":
        return len(words) >= 4 and sdk_integer(words[1]) and 1 <= int(words[1]) <= 64 and words[2] in SDK_MUTATION and sdk_simple(words[2:])
    if cmd == "when":
        return len(words) >= 6 and sdk_operand(words[1]) and words[2] in SDK_COMPARE and sdk_operand(words[3]) and (words[4] in SDK_MUTATION or words[4] in {"show", "unsetvar"}) and sdk_simple(words[4:])
    if cmd in ALLOWED:
        return cmd == "echo" or len(words) == 1 or (cmd == "update" and words[1:] == ["status"])
    return sdk_simple(words)

def ui_field(value, limit):
    return 0 < len(value) < limit and all(32 <= ord(c) <= 126 and c not in "|<>&$" for c in value)

def modern_ui(line, seen):
    key, sep, value = line[4:].partition("=")
    if not sep:
        return None
    choices = {"theme": {"system", "midnight", "light"},
               "accent": {"blue", "teal", "violet", "amber", "rose"},
               "layout": {"grid", "stack"}}
    if key in choices or key == "badge":
        if key in seen:
            return False
        seen.add(key)
        return ui_field(value, 30) if key == "badge" else value in choices[key]
    if key == "draw":
        count = sum(k.startswith("draw-") for k in seen)
        p = value.split("|")
        if count >= 16 or len(p) != 6 or p[0] not in {"rect", "line"} or not all(sdk_integer(x) and 0 <= int(x) <= 100 for x in p[1:5]) or p[5] not in {"blue", "teal", "violet", "amber", "rose", "white", "gray"}:
            return False
        x,y,a,b = map(int,p[1:5])
        if p[0] == "rect" and (not a or not b or x+a>100 or y+b>100):
            return False
        seen.add("draw-"+str(count))
        return True
    if key in {"card", "progress", "note", "input", "canvas"}:
        count = sum(1 for k in seen if k.startswith("widget-"))
        if count >= 8:
            return False
        seen.add("widget-" + str(count))
        if key in {"note", "canvas"}:
            if key == "canvas":
                if "canvas" in seen:
                    return False
                seen.add("canvas")
            return ui_field(value, 65)
        if key == "input":
            p = value.split("|")
            if len(p) != 2 or not ui_field(p[0],65) or not SDK_NAME.fullmatch(p[1]) or "input-"+p[1] in seen or sum(k.startswith("input-") for k in seen)>=4:
                return False
            seen.add("input-"+p[1])
            return True
        fields = value.split("|")
        if len(fields) != (3 if key == "progress" else 2):
            return False
        return ui_field(fields[0], 65) and len(fields[1]) < 19 and sdk_operand(fields[1]) and (key == "card" or (sdk_integer(fields[2]) and int(fields[2]) > 0))
    return None

def validate_package(raw, app_id):
    if not 70 <= len(raw) <= MAX_BYTES or any(c != 10 and not 32 <= c <= 126 for c in raw):
        raise ValueError("invalid or oversized package")
    text = raw.decode("ascii")
    if not text.startswith("FAPP/1\n") or "\r" in text:
        raise ValueError("invalid FAPP/1 header")
    meta, sep, script = text.partition("\n\n")
    if not sep:
        raise ValueError("missing code")
    lines = meta.splitlines()
    if len(lines) != 5:
        raise ValueError("invalid metadata")
    vals = {}
    for line in lines[1:]:
        key, eq, value = line.partition("=")
        if not eq or key in vals or key not in ("id", "name", "version", "summary"):
            raise ValueError("invalid manifest")
        vals[key] = value
    if set(vals) != {"id", "name", "version", "summary"} or vals["id"] != app_id:
        raise ValueError("wrong app")
    if not APP_ID.fullmatch(vals["id"]) or not VERSION.fullmatch(vals["version"]):
        raise ValueError("invalid id/version")
    semver_key(vals["version"])
    if len(vals["name"]) > 40 or not NAME.fullmatch(vals["name"]) or not NAME.fullmatch(vals["summary"]):
        raise ValueError("invalid name/summary")
    if not script.endswith("\n"):
        raise ValueError("script must end with newline")
    title = desc = buttons = commands = 0
    modern_seen = set()
    for number, line in enumerate(script.split("\n")[:-1], 1):
        if len(line) > 182:
            raise ValueError(f"line too long: {number}")
        if line.startswith("#ui:"):
            if line.startswith("#ui:title="):
                title += 1
                valid = title == 1 and ui_field(line[10:], 70)
            elif line.startswith("#ui:text="):
                desc += 1
                valid = desc == 1 and ui_field(line[9:], 164)
            elif line.startswith("#ui:button="):
                buttons += 1
                caption, sep, action = line[11:].partition("|")
                valid = buttons <= 12 and bool(sep) and ui_field(caption, 30) and command_allowed(action)
            else:
                valid = modern_ui(line, modern_seen)
            if not valid:
                raise ValueError(f"invalid GUI directive on line {number}")
        elif line and not line.startswith("#"):
            if not command_allowed(line):
                raise ValueError(f"invalid command on line {number}")
            commands += 1
    if any(k.startswith("draw-") for k in modern_seen) and "canvas" not in modern_seen:
        raise ValueError("draw directives require a canvas")
    if not commands:
        raise ValueError("package contains no commands")
    return vals

def semver_key(version):
    """Return SemVer-compatible ordering, rejecting unsupported huge versions."""
    m = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)(?:-([a-z0-9.-]+))?", version)
    if not m or len(version) > 24:
        raise ValueError("invalid or oversized release version")
    core = []
    for part in m.groups()[:3]:
        if (len(part) > 1 and part.startswith("0")) or int(part) > 0xFFFFFFFF:
            raise ValueError("invalid numeric component")
        core.append(int(part))
    suffix = m.group(4)
    if suffix is None:
        return (*core, 1, ())
    fields = suffix.split(".")
    if any(not f for f in fields):
        raise ValueError("empty prerelease identifier")
    identifiers = []
    for f in fields:
        if f.isdigit():
            if len(f) > 1 and f[0] == "0":
                raise ValueError("prerelease numeric leading zero")
            identifiers.append((0, int(f)))
        else:
            identifiers.append((1, f))
    return (*core, 0, tuple(identifiers))


def build_app(directory):
    data = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if set(data) != {"id", "name", "version", "summary"}:
        raise ValueError("manifest must contain id, name, version, summary")
    if not all(isinstance(v, str) for v in data.values()):
        raise ValueError("manifest values must be strings")
    if not ID_RE.fullmatch(data["id"]) or directory.name != data["id"]:
        raise ValueError("invalid id or mismatched directory")
    version = data["version"]
    if not VER_RE.fullmatch(version) or len(version) > 24:
        raise ValueError("invalid or oversized version")
    core, _, pre = version.partition("-")
    for token in core.split("."):
        if (len(token) > 1 and token[0] == "0") or int(token) > 0xFFFFFFFF:
            raise ValueError("invalid SemVer core")
    if pre:
        for identifier in pre.split("."):
            if not identifier or (identifier.isdigit() and
                                  len(identifier) > 1 and identifier[0] == "0"):
                raise ValueError("invalid SemVer prerelease")
    for field, limit in (("name", 40), ("summary", 75)):
        value = data[field]
        if not 2 <= len(value) <= limit or not re.fullmatch(r"[A-Za-z0-9 .,:!?+/_()\-]+", value):
            raise ValueError("invalid " + field)
    script = (directory / "main.fsh").read_text(encoding="utf-8")
    if not script.endswith("\n") or any(
        c != "\n" and not (" " <= c <= "~") for c in script
    ):
        raise ValueError("script must use printable ASCII and LF line endings")
    for number, line in enumerate(script.splitlines(), 1):
        if len(line) > 180:
            raise ValueError(f"line {number}: too long")
    text = "FAPP/1\n" + "".join(f"{k}={data[k]}\n" for k in ("id","name","version","summary")) + "\n" + script
    raw = text.encode("ascii")
    if len(raw) > MAX_SIZE:
        raise ValueError("package exceeds 8191 bytes")
    validate_package(raw, data["id"])
    return data, raw

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--app")
    parser.add_argument("--output", default="dist")
    args = parser.parse_args()
    if args.all == bool(args.app):
        parser.error("choose --all or --app")
    base = ROOT / "apps"
    dirs = sorted(p for p in base.iterdir() if p.is_dir()) if args.all else [base / args.app]
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    catalog = []
    for d in dirs:
        info, raw = build_app(d)
        filename = f"{info['id']}-v{info['version']}.app.pkg"
        (output / filename).write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        (output / (filename + ".sha256")).write_text(digest + "  " + filename + "\n")
        catalog.append({**info, "file": filename, "tag": f"app-{info['id']}-v{info['version']}", "sha256":digest, "size":len(raw)})
        print("Built", filename, "size", len(raw))
    (output / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n")

if __name__ == "__main__":
    main()
