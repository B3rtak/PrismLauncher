#!/usr/bin/env python3
"""Fail if a Mach-O file needs a newer macOS, or a symbol/library that macOS 11 lacks.

usage: check_compat.py <MacOSX11.sdk> <dir-or-file>...
"""
import os, re, subprocess, sys

ARCH = "x86_64"
sdk, roots = sys.argv[1], sys.argv[2:]
MAGIC = {b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"}


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


known, libs = set(), set()
for base in ("usr/lib", "System/Library"):
    for d, _, names in os.walk(os.path.join(sdk, base)):
        for n in names:
            if not n.endswith(".tbd"):
                continue
            text = open(os.path.join(d, n), errors="replace").read()
            libs.update(re.findall(r"install-name:\s*'?([^'\s]+)", text))
            for key, body in re.findall(r"([\w-]+):\s*\[([^\]]*)\]", text):
                names_ = [s.strip().strip("'\"") for s in body.split(",")]
                if key.endswith("symbols"):
                    known.update(names_)
                elif key == "objc-classes":
                    for c in names_:
                        known.update({f"_OBJC_CLASS_$_{c}", f"_OBJC_METACLASS_$_{c}"})
                elif key == "objc-eh-types":
                    known.update(f"_OBJC_EHTYPE_$_{c}" for c in names_)
                elif key == "objc-ivars":
                    known.update(f"_OBJC_IVAR_$_{c}" for c in names_)
if len(known) < 10000:
    sys.exit(f"SDK parse failed: only {len(known)} symbols")

files = []
for r in roots:
    walk = [r] if os.path.isfile(r) else [os.path.join(d, n) for d, _, ns in os.walk(r) for n in ns]
    for p in walk:
        if not os.path.islink(p) and open(p, "rb").read(4) in MAGIC and ARCH in run("lipo", "-archs", p):
            files.append(p)

# symbols from libraries shipped alongside are not the system's business
bundled = {os.path.basename(p).split(".")[0] for p in files}
bad = 0
for p in sorted(files):
    problems = []
    build = run("vtool", "-arch", ARCH, "-show-build", p)
    m = re.search(r"(?:minos|LC_VERSION_MIN_MACOSX[\s\S]*?version) ([\d.]+)", build)
    minos = m.group(1) if m else "?"
    if m and tuple(map(int, minos.split(".")))[:1] > (11,):
        problems.append(f"minos {minos}")
    for line in run("otool", "-arch", ARCH, "-l", p).split("Load command")[1:]:
        if "cmd LC_LOAD_DYLIB" in line:
            lib = re.search(r"name (\S+)", line).group(1)
            if lib.startswith(("/usr/lib", "/System")) and lib not in libs:
                problems.append(f"missing library {lib}")
    for line in run("nm", "-arch", ARCH, "-m", "-u", p).splitlines():
        m = re.search(r"\(undefined\) (weak )?external (\S+) \(from (\S+?)\)", line)
        if not m or m.group(1):
            continue
        sym, src = m.group(2), m.group(3)
        if src.split(".")[0] in bundled or sym in known:
            continue
        problems.append(f"missing symbol {sym} ({src})")
    print(("FAIL " if problems else "ok   ") + f"{minos:6} {os.path.basename(p)}")
    for x in problems:
        print("       " + x)
    bad += bool(problems)
print(f"{len(files)} files, {bad} incompatible, {len(known)} SDK symbols")
sys.exit(1 if bad or not files else 0)
