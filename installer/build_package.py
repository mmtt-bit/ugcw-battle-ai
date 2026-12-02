#!/usr/bin/env python3
"""Build the release package of UGCW Battle AI from the repository.

    python installer/build_package.py --dll path/to/modded/Assembly-CSharp.dll

Writes dist/ugcw-battle-ai-v<VERSION>/ and dist/ugcw-battle-ai-v<VERSION>.zip (the folder layout players know:
START_HERE.txt, readme.txt, server/, game-dll/, plugin-source/ ... plus INSTALL.bat and installer/).
The modded game DLL is never in git: pass the one built with dnSpy (or taken from the previous release package).
installer/ugcw-battle-ai.iss then turns the folder into UGCW-Battle-AI-v<VERSION>-Setup.exe (Inno Setup 6).
Standard library only.
"""
import argparse
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"__pycache__", "logs", "reports", "claude_workdir"}
MOD_MARKER = b"UgcwAi"

# (source in the repo, destination in the package)
FILES = [
    ("START_HERE.txt", "START_HERE.txt"),
    ("CHANGELOG.md", "CHANGELOG.md"),
    ("LICENSE", "LICENSE"),
    ("docs/user-guide.txt", "readme.txt"),
    ("docs/configuration.md", "CONFIGURATION.md"),
    ("plugin/INSTALL.txt", "PLUGIN_INSTALL.txt"),
    ("docs/token-usage.md", "docs/token-usage.md"),
    ("installer/setup_wizard.py", "installer/setup_wizard.py"),
]
CRLF_FILES = [("installer/INSTALL.bat", "INSTALL.bat"), ("installer/HOW_TO_INSTALL.txt", "HOW_TO_INSTALL.txt")]


def read_version():
    with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as fh:
        version = fh.read().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?", version):
        sys.exit("VERSION is not a version number: %r" % version)
    return version


def copy_dir(src, dst, pattern=None):
    for root, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        out = os.path.join(dst, os.path.relpath(root, src))
        os.makedirs(out, exist_ok=True)
        for name in sorted(files):
            if name.endswith(".pyc") or (pattern and not re.fullmatch(pattern, name)):
                continue
            shutil.copy2(os.path.join(root, name), os.path.join(out, name))


def build(dll, out_dir):
    version = read_version()
    with open(dll, "rb") as fh:
        if MOD_MARKER not in fh.read():
            sys.exit("%s is not the modded DLL (no UgcwAi classes inside)" % dll)
    name = "ugcw-battle-ai-v" + version
    pkg = os.path.join(out_dir, name)
    if os.path.exists(pkg):
        # Only ever our own build output; refuse rather than wipe anything else.
        if not os.path.exists(os.path.join(pkg, "START_HERE.txt")):
            sys.exit("%s exists and does not look like a package build: move it away first" % pkg)
        shutil.rmtree(pkg)
    os.makedirs(pkg)

    for src, dst in FILES:
        os.makedirs(os.path.dirname(os.path.join(pkg, dst)) or pkg, exist_ok=True)
        shutil.copy2(os.path.join(ROOT, src), os.path.join(pkg, dst))
    for src, dst in CRLF_FILES:
        with open(os.path.join(ROOT, src), encoding="utf-8") as fh:
            text = fh.read().replace("@VERSION@", version)
        with open(os.path.join(pkg, dst), "wb") as fh:
            fh.write(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii"))
    copy_dir(os.path.join(ROOT, "server"), os.path.join(pkg, "server"))
    copy_dir(os.path.join(ROOT, "plugin"), os.path.join(pkg, "plugin-source"), r".*\.cs")
    os.makedirs(os.path.join(pkg, "game-dll"))
    shutil.copy2(dll, os.path.join(pkg, "game-dll", "Assembly-CSharp.dll"))

    wizard = os.path.join(pkg, "installer", "setup_wizard.py")
    with open(wizard, encoding="utf-8") as fh:
        text = fh.read()
    text, n = re.subn(r'^MOD_VERSION = "[^"]*"', 'MOD_VERSION = "%s"' % version, text, count=1, flags=re.M)
    if n != 1:
        sys.exit("MOD_VERSION not found in setup_wizard.py")
    with open(wizard, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)

    zip_path = pkg + ".zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(pkg):
            dirs.sort()
            for f in sorted(files):
                full = os.path.join(root, f)
                z.write(full, os.path.relpath(full, out_dir))
    print("Package: %s" % pkg)
    print("Zip:     %s" % zip_path)
    return pkg, zip_path


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dll", required=True, help="the modded Assembly-CSharp.dll")
    p.add_argument("--out", default=os.path.join(ROOT, "dist"), help="output folder (default: dist/)")
    a = p.parse_args()
    build(os.path.abspath(a.dll), os.path.abspath(a.out))


if __name__ == "__main__":
    main()
