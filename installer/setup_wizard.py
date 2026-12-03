#!/usr/bin/env python3
"""UGCW Battle AI - setup wizard.

Started by INSTALL.bat (at the root of the release package) once a suitable Python is available. Standard library only, Python 3.8+ syntax.

Modes:
  (default)        full install: game DLL, planner server, model, options, launchers
  --reconfigure    change the model and the options of an existing install (config.json only)
  --reapply-dll    copy the modded DLL into the game again (after a Steam update / file check)
  --restore-dll    put the original game DLL back

Nothing is ever deleted: every file that would be overwritten with different content is copied
first into <install dir>/backup-<date>/ (or kept as Assembly-CSharp.dll.original for the game DLL).
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

MOD_VERSION = "0.1.5-beta"  # set from VERSION by installer/build_package.py
STEAM_APP_ID = "502520"  # Ultimate General: Civil War
DLL_NAME = "Assembly-CSharp.dll"
ORIGINAL_SUFFIX = ".original"
MOD_MARKER = b"UgcwAi"
DEFAULT_INSTALL_DIR = r"C:\ugcw-ai" if os.name == "nt" else os.path.expanduser("~/ugcw-ai")
SERVER_PORT = 8765
INFO_FILE = "install-info.json"
DOC_FILES = ("START_HERE.txt", "readme.txt", "CONFIGURATION.md", "CHANGELOG.md", "PLUGIN_INSTALL.txt")
IS_WINDOWS = os.name == "nt"
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")

_log_lines = []


# --------------------------------------------------------------------------- console helpers

def log(msg):
    """Keep a line for install-log.txt (English, for bug reports)."""
    _log_lines.append("%s %s" % (datetime.datetime.now().strftime("%H:%M:%S"), msg))


def say(msg=""):
    print(msg)
    if msg.strip():
        log("| " + msg.strip())


def step(n, total, title):
    print()
    print("=" * 70)
    print("  STEP %d/%d - %s" % (n, total, title))
    print("=" * 70)
    log("== step %d/%d: %s" % (n, total, title))


def warn(msg):
    say("  [!] " + msg)


def ok(msg):
    say("  [OK] " + msg)


def ask(prompt, default=None):
    suffix = " [%s]" % default if default not in (None, "") else ""
    try:
        answer = input("  %s%s: " % (prompt, suffix)).strip().strip('"')
    except EOFError:
        answer = ""
    if not answer and default is not None:
        answer = default
    log("? %s -> %r" % (prompt, answer if "key" not in prompt.lower() else ("<hidden>" if answer else "")))
    return answer


def ask_yes_no(prompt, default=True):
    hint = "Y/n" if default else "y/N"
    while True:
        try:
            answer = input("  %s [%s]: " % (prompt, hint)).strip().lower()
        except EOFError:
            answer = ""
        if not answer:
            log("? %s -> default %s" % (prompt, default))
            return default
        if answer in ("y", "yes", "o", "oui"):
            log("? %s -> yes" % prompt)
            return True
        if answer in ("n", "no", "non"):
            log("? %s -> no" % prompt)
            return False
        print("  Please answer Y (yes) or N (no).")


def ask_choice(prompt, options, default=1):
    """options: list of (label, description). Returns the 0-based index."""
    print()
    print("  " + prompt)
    for i, (label, desc) in enumerate(options, 1):
        mark = "  (recommended)" if i == default else ""
        print("    %d) %s%s" % (i, label, mark))
        for line in wrap(desc, 62):
            print("         " + line)
    while True:
        raw = ask("Your choice (1-%d)" % len(options), str(default))
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return int(raw) - 1
        print("  Please type a number between 1 and %d." % len(options))


def wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def pause(msg="Press Enter to continue..."):
    try:
        input("  " + msg)
    except EOFError:
        pass


# --------------------------------------------------------------------------- files

def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_modded_dll(path):
    try:
        with open(path, "rb") as fh:
            return MOD_MARKER in fh.read()
    except OSError:
        return False


def backup_file(path, backup_root, rel):
    """Copy path to backup_root/rel before it gets overwritten. Returns the backup path."""
    dest = os.path.join(backup_root, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(path, dest)
    log("backup %s -> %s" % (path, dest))
    return dest


def copy_tree_safely(src, dst, backup_root, skip_dirs=("__pycache__",)):
    """Copy src into dst. Existing files with different content are backed up first. Returns (copied, backed_up)."""
    copied, backed = 0, []
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        rel_root = os.path.relpath(root, src)
        out_root = os.path.normpath(os.path.join(dst, rel_root))
        os.makedirs(out_root, exist_ok=True)
        for name in files:
            s = os.path.join(root, name)
            d = os.path.join(out_root, name)
            rel = os.path.normpath(os.path.join(rel_root, name))
            if os.path.exists(d):
                if file_hash(s) == file_hash(d):
                    continue
                backed.append(backup_file(d, backup_root, rel))
            shutil.copy2(s, d)
            copied += 1
    log("copied %d file(s) from %s to %s, %d backed up" % (copied, src, dst, len(backed)))
    return copied, backed


def write_text(path, text, encoding="utf-8", newline="\n"):
    with open(path, "w", encoding=encoding, newline=newline) as fh:
        fh.write(text)


# --------------------------------------------------------------------------- game detection

def _reg_value(hive, key, value):
    try:
        import winreg
        with winreg.OpenKey(hive, key) as k:
            return winreg.QueryValueEx(k, value)[0]
    except (OSError, ImportError):
        return None


def steam_roots():
    roots = []
    if IS_WINDOWS:
        import winreg
        for hive, key, value in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")):
            v = _reg_value(hive, key, value)
            if v:
                roots.append(v)
        roots += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    else:
        roots += [os.path.expanduser("~/.steam/steam"), os.path.expanduser("~/.local/share/Steam")]
    out = []
    for r in roots:
        r = os.path.normcase(os.path.normpath(r))
        if os.path.isdir(r) and r not in out:
            out.append(r)
    return out


def steam_libraries():
    libs = []
    for root in steam_roots():
        libs.append(root)
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        try:
            with open(vdf, "r", encoding="utf-8", errors="replace") as fh:
                for m in re.finditer(r'"path"\s+"([^"]+)"', fh.read()):
                    libs.append(m.group(1).replace("\\\\", "\\"))
        except OSError:
            pass
    out = []
    for lib in libs:
        lib = os.path.normcase(os.path.normpath(lib))
        if os.path.isdir(lib) and lib not in out:
            out.append(lib)
    return out


def find_managed_dll(folder):
    """Accept the game folder, its <name>_Data folder or the Managed folder itself."""
    if not folder or not os.path.isdir(folder):
        return None
    for pattern in (os.path.join(folder, DLL_NAME),
                    os.path.join(folder, "Managed", DLL_NAME),
                    os.path.join(folder, "*_Data", "Managed", DLL_NAME)):
        hits = sorted(glob.glob(pattern))
        if hits:
            return os.path.normpath(hits[0])
    return None


def game_dir_from_dll(dll):
    # <game>/<name>_Data/Managed/Assembly-CSharp.dll
    return os.path.dirname(os.path.dirname(os.path.dirname(dll)))


def game_candidates():
    found = []
    for lib in steam_libraries():
        apps = os.path.join(lib, "steamapps")
        manifest = os.path.join(apps, "appmanifest_%s.acf" % STEAM_APP_ID)
        try:
            with open(manifest, "r", encoding="utf-8", errors="replace") as fh:
                m = re.search(r'"installdir"\s+"([^"]+)"', fh.read())
                if m:
                    found.append(os.path.join(apps, "common", m.group(1)))
        except OSError:
            pass
        common = os.path.join(apps, "common")
        try:
            for name in os.listdir(common):
                low = name.lower()
                if "ultimate general" in low and "civil war" in low:
                    found.append(os.path.join(common, name))
        except OSError:
            pass
    if IS_WINDOWS:
        try:
            import winreg
            base = r"SOFTWARE\WOW6432Node\GOG.com\Games"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, i)
                    except OSError:
                        break
                    i += 1
                    name = _reg_value(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub, "gameName") or ""
                    if "civil war" in name.lower() and "ultimate general" in name.lower():
                        p = _reg_value(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub, "path")
                        if p:
                            found.append(p)
        except (OSError, ImportError):
            pass
        found += [r"C:\GOG Games\Ultimate General Civil War",
                  r"C:\Program Files (x86)\GOG Galaxy\Games\Ultimate General Civil War"]
    out = []
    for f in found:
        dll = find_managed_dll(f)
        if dll and dll not in out:
            out.append(dll)
    return out


def browse_folder(title):
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askdirectory(title=title)
        root.destroy()
        return os.path.normpath(path) if path else ""
    except Exception as e:  # no display, no tkinter...
        log("folder dialog unavailable: %s" % e)
        return ""


def choose_game_dll(preset=None):
    if preset:
        dll = find_managed_dll(preset)
        if dll:
            ok("Game found: %s" % game_dir_from_dll(dll))
            return dll
        warn("No %s found under %s" % (DLL_NAME, preset))
    say("  Looking for Ultimate General: Civil War (Steam, GOG)...")
    cands = game_candidates()
    if len(cands) == 1:
        ok("Game found: %s" % game_dir_from_dll(cands[0]))
        if ask_yes_no("Is this the right game folder?", True):
            return cands[0]
    elif len(cands) > 1:
        idx = ask_choice("Several copies of the game were found. Which one do you play?",
                         [(game_dir_from_dll(c), "") for c in cands])
        return cands[idx]
    else:
        warn("The game was not found automatically.")
    while True:
        say("  Please show me the game folder (the one that contains the game's .exe).")
        say("  Steam: right-click the game in your library > Manage > Browse local files.")
        path = ""
        if ask_yes_no("Open a folder selection window?", True):
            path = browse_folder("Select the Ultimate General: Civil War folder")
        if not path:
            path = ask("Or type / paste the folder path here")
        dll = find_managed_dll(path)
        if dll:
            ok("Game DLL found: %s" % dll)
            return dll
        warn("No <game>_Data\\Managed\\%s in that folder. Try again." % DLL_NAME)


def game_running(dll):
    """True when the game's process is running (Windows only)."""
    if not IS_WINDOWS:
        return False
    data_dir = os.path.basename(os.path.dirname(os.path.dirname(dll)))  # <name>_Data
    exe = data_dir[:-5] + ".exe" if data_dir.endswith("_Data") else None
    if not exe:
        return False
    try:
        # tasklist answers in the console's OEM code page (cp850 on a French Windows, with 0xFF non-breaking
        # spaces): read bytes and decode leniently, never as UTF-8 (the default of Python 3.15+).
        raw = subprocess.run(["tasklist", "/FI", "IMAGENAME eq %s" % exe, "/NH"],
                             capture_output=True, timeout=15).stdout or b""
    except (OSError, subprocess.SubprocessError) as e:
        log("tasklist failed: %s" % e)
        return False
    return exe.lower() in raw.decode(bat_encoding(), errors="replace").lower()


# --------------------------------------------------------------------------- game DLL

def install_dll(game_dll, mod_dll, backup_root):
    """Back up the original game DLL once, then copy the modded one. Returns True on success."""
    original = game_dll + ORIGINAL_SUFFIX
    new_hash = file_hash(mod_dll)
    while game_running(game_dll):
        warn("The game is running. Please close it completely.")
        pause("Press Enter once the game is closed...")

    if file_hash(game_dll) == new_hash:
        ok("The modded DLL of this version is already installed.")
        if not os.path.exists(original):
            warn("No backup of the original DLL (%s) exists." % os.path.basename(original))
        return True

    current_modded = is_modded_dll(game_dll)
    if not current_modded:
        if os.path.exists(original) and file_hash(original) != file_hash(game_dll):
            # The game DLL changed since the last backup: a game update. Keep the old backup, take a fresh one.
            older = original + "." + STAMP
            os.replace(original, older)
            warn("The game's DLL changed since the last install (game update?). The previous backup is kept as")
            say("      %s" % older)
        if not os.path.exists(original):
            shutil.copy2(game_dll, original)
            ok("Original game DLL backed up as %s" % os.path.basename(original))
        else:
            ok("Original game DLL already backed up (%s)" % os.path.basename(original))
    else:
        if os.path.exists(original) and not is_modded_dll(original):
            ok("An earlier version of the mod is installed; the original backup is kept.")
        else:
            warn("An earlier version of the mod is installed and there is NO clean backup of the")
            warn("original game DLL. To get one: Steam > right-click the game > Properties >")
            warn("Installed Files > Verify integrity of game files, then run INSTALL.bat again.")
            if not ask_yes_no("Install anyway (you can still restore with Steam later)?", False):
                return False
        backup_file(game_dll, backup_root, os.path.join("game-dll-previous", DLL_NAME))

    while True:
        try:
            shutil.copy2(mod_dll, game_dll)
            break
        except PermissionError:
            warn("Windows refused to write into the game folder.")
            warn("Close the game, or run INSTALL.bat with right-click > Run as administrator.")
            if not ask_yes_no("Try again?", True):
                return False
    if file_hash(game_dll) != new_hash:
        warn("The copy of the DLL could not be verified.")
        return False
    ok("Modded DLL installed in %s" % os.path.dirname(game_dll))
    return True


def restore_dll(game_dll):
    original = game_dll + ORIGINAL_SUFFIX
    if not os.path.exists(original):
        warn("No backup %s found. Use Steam > Verify integrity of game files instead." % original)
        return False
    while game_running(game_dll):
        warn("The game is running. Please close it completely.")
        pause("Press Enter once the game is closed...")
    try:
        shutil.copy2(original, game_dll)
    except PermissionError:
        warn("Windows refused to write into the game folder: run this as administrator.")
        return False
    ok("Original game DLL restored. The mod is off; the backup file is kept.")
    return True


# --------------------------------------------------------------------------- config.json

def _block_span(lines, block):
    head = '  "%s": {' % block
    for i, line in enumerate(lines):
        if line.rstrip() == head:
            for j in range(i + 1, len(lines)):
                if re.match(r"^  \}", lines[j]):
                    return i + 1, j
    return None


def _set_scalar(lines, block, key, value):
    if block:
        span = _block_span(lines, block)
        if not span:
            return False
        indent, rng = "    ", range(*span)
    else:
        indent, rng = "  ", range(len(lines))
    pat = re.compile(r'^%s"%s": (.*?)(,?)\s*$' % (indent, re.escape(key)))
    for i in rng:
        m = pat.match(lines[i])
        if not m:
            continue
        current = m.group(1)
        if current in ("[]", "{}") or not current.startswith(("{", "[")):
            lines[i] = '%s"%s": %s%s' % (indent, key, json.dumps(value, ensure_ascii=False), m.group(2))
            return True
    return False


def update_config_text(text, changes):
    """changes: list of (block or None, key, value). Edits the lines in place to keep the file's layout;
    falls back to a plain json dump if the result does not parse to the expected content."""
    expected = json.loads(text)
    for block, key, value in changes:
        (expected.setdefault(block, {}) if block else expected)[key] = value
    lines = text.split("\n")
    edited = all(_set_scalar(lines, b, k, v) for b, k, v in changes)
    new_text = "\n".join(lines)
    try:
        if edited and json.loads(new_text) == expected:
            return new_text
    except ValueError:
        pass
    log("config: layout-preserving edit failed, writing a plain json dump")
    return json.dumps(expected, indent=2, ensure_ascii=False) + "\n"


def read_json(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def old_value(old, block, key, default):
    if not isinstance(old, dict):
        return default
    src = old.get(block, {}) if block else old
    return src.get(key, default) if isinstance(src, dict) else default


# --------------------------------------------------------------------------- model backends

def run_quiet(args, timeout=30, **kw):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace", **kw)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return None, str(e)


def find_exe(name, extra):
    exe = shutil.which(name)
    if exe:
        return exe
    for p in extra:
        p = os.path.expandvars(os.path.expanduser(p))
        if os.path.isfile(p):
            return p
    return None


def new_console(args):
    """Start a program in its own console window (Windows) and do not wait for it."""
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    return subprocess.Popen(args, creationflags=flags)


def http_get_json(url, headers=None, timeout=5):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def setup_claude_code(old):
    say("  Claude is used through Claude Code, with your Claude Pro or Max subscription (no API key).")
    say("  Each planning turn counts against the usage limits of your subscription.")
    extra = [r"%USERPROFILE%\.local\bin\claude.exe", r"%APPDATA%\npm\claude.cmd", "~/.local/bin/claude"]
    exe = find_exe("claude", extra)
    if not exe:
        warn("Claude Code is not installed on this PC.")
        if IS_WINDOWS and ask_yes_no("Install Claude Code now (official installer from claude.ai)?", True):
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                            "irm https://claude.ai/install.ps1 | iex"])
            exe = find_exe("claude", extra)
        if not exe:
            warn("Claude Code was not found. Install it later (see readme.txt, CHOOSING A MODEL),")
            warn("then run 'Change model or options.bat' in the install folder.")
    if exe:
        code, out = run_quiet([exe, "--version"], 60)
        ok("Claude Code found: %s %s" % (exe, out.strip().splitlines()[0] if out.strip() else ""))
        if ask_yes_no("Do you need to log in to your Claude account (first use on this PC)?", False):
            say("  A new window opens with Claude Code: follow the login steps in your browser,")
            say("  then type /exit in that window and come back here.")
            new_console([exe])
            pause("Press Enter here once you are logged in...")
    model_opts = [("sonnet", "Sonnet: good orders, about 6 s per call. Best balance."),
                  ("opus", "Opus: strongest, slower, uses your usage limits much faster."),
                  ("haiku", "Haiku: fastest and cheapest, weaker commander.")]
    cur = old_value(old, "claude_code", "model", "sonnet")
    default = next((i for i, (m, _) in enumerate(model_opts, 1) if m == cur), 1)
    i = ask_choice("Which Claude model?", model_opts, default)
    model = model_opts[i][0]
    if exe and ask_yes_no("Send a short test message to Claude now?", True):
        say("  Testing (this can take up to a minute)...")
        code, out = run_quiet([exe, "-p", "Reply with the single word READY.", "--model", model], 180)
        if code == 0:
            ok("Claude answered: %s" % out.strip()[:60])
        else:
            warn("The test failed: %s" % out.strip()[:300])
            warn("Check that you are logged in (run 'claude' once). You can continue anyway.")
    saver = ask_choice("Usage of your Claude subscription",
                       [("Normal", "At most one call every 150 s of play (the mod's default)."),
                        ("Saver", "At most one call every 240 s: fewer calls, a slower-reacting AI.")],
                       2 if old_value(old, "economy", "min_call_gap_s", 150) >= 240 else 1)
    command = "claude" if (not exe or shutil.which("claude")) else exe
    return [(None, "backend", "claude_code"),
            ("claude_code", "command", command),
            ("claude_code", "model", model),
            ("economy", "min_call_gap_s", 240 if saver == 1 else 150)]


def setup_ollama(old):
    say("  Ollama runs a model on your own PC: free and private, but it needs a good graphics card.")
    extra = [r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe", r"%ProgramFiles%\Ollama\ollama.exe"]
    exe = find_exe("ollama", extra)
    if not exe:
        warn("Ollama is not installed on this PC.")
        winget = shutil.which("winget") if IS_WINDOWS else None
        if winget and ask_yes_no("Install Ollama now with winget (Windows package manager)?", True):
            subprocess.run([winget, "install", "-e", "--id", "Ollama.Ollama",
                            "--accept-package-agreements", "--accept-source-agreements"])
        elif ask_yes_no("Open the Ollama download page in your browser?", True):
            webbrowser.open("https://ollama.com/download")
            pause("Install Ollama, start it, then press Enter here...")
        exe = find_exe("ollama", extra)
    base_url = old_value(old, "ollama", "base_url", "http://localhost:11434")
    installed = []
    try:
        installed = [m.get("name", "") for m in http_get_json(base_url.rstrip("/") + "/api/tags").get("models", [])]
        ok("Ollama is running (%d model(s) installed)." % len(installed))
    except (OSError, ValueError, urllib.error.URLError) as e:
        warn("Ollama does not answer on %s (%s)." % (base_url, getattr(e, "reason", e)))
        warn("Start the Ollama app before the server. Continuing.")
    cur = old_value(old, "ollama", "model", "gemma4:12b")
    opts = [(cur, "The model set in config.json (gemma4:12b by default in this release).")]
    opts += [(m, "Already installed.") for m in installed if m != cur]
    opts.append(("Another model", "Type an Ollama model name (see ollama.com/library)."))
    i = ask_choice("Which Ollama model?", opts, 1)
    model = ask("Model name", cur) if i == len(opts) - 1 else opts[i][0]
    if exe and model not in installed and ask_yes_no("Download the model %s now (several GB)?" % model, True):
        subprocess.run([exe, "pull", model])
    say("  Tip: models that follow JSON instructions well play better; small models tend to be passive.")
    return [(None, "backend", "ollama"), ("ollama", "base_url", base_url), ("ollama", "model", model)]


def setup_openai_compatible(old):
    say("  Any server that speaks the OpenAI API: LM Studio, llama.cpp server, vLLM, or a hosted API.")
    base_url = ask("Server address (base URL)", old_value(old, "openai_compatible", "base_url",
                                                         "http://localhost:1234/v1"))
    api_key = ask("API key (leave empty for a local server)", old_value(old, "openai_compatible", "api_key", ""))
    if api_key:
        warn("The key is stored in plain text in config.json: do not share that file.")
    models = []
    try:
        hdr = {"Authorization": "Bearer " + api_key} if api_key else {}
        models = [m.get("id", "") for m in http_get_json(base_url.rstrip("/") + "/models", hdr).get("data", [])]
        ok("Server answered, %d model(s): %s" % (len(models), ", ".join(models[:8])))
    except (OSError, ValueError, urllib.error.URLError) as e:
        warn("No answer from %s/models (%s). Check that the server is running." % (base_url.rstrip("/"),
                                                                                 getattr(e, "reason", e)))
    default_model = old_value(old, "openai_compatible", "model", "your-model-name")
    if default_model == "your-model-name" and models:
        default_model = models[0]
    model = ask("Model name", default_model)
    return [(None, "backend", "openai_compatible"), ("openai_compatible", "base_url", base_url),
            ("openai_compatible", "model", model), ("openai_compatible", "api_key", api_key)]


def choose_backend(old):
    opts = [("Claude (Claude Code)", "Uses your Claude Pro or Max subscription. The most coherent commander "
                                     "so far. Needs an Internet connection."),
            ("Ollama (local model)", "Free, runs on your PC, needs a recent graphics card. Weaker and more "
                                     "passive than Claude."),
            ("OpenAI-compatible server", "LM Studio, llama.cpp, vLLM or a hosted API with a key. For "
                                         "experienced users."),
            ("Test mode (no model)", "Trivial orders, only to check that the game and the server talk to "
                                     "each other.")]
    keys = ["claude_code", "ollama", "openai_compatible", "placeholder"]
    cur = old_value(old, None, "backend", "claude_code")
    i = ask_choice("Which model should command the AI army?", opts, keys.index(cur) + 1 if cur in keys else 1)
    print()
    if i == 0:
        return setup_claude_code(old)
    if i == 1:
        return setup_ollama(old)
    if i == 2:
        return setup_openai_compatible(old)
    return [(None, "backend", "placeholder")]


def choose_options(old):
    modes = [("LLM plus", "The model commands. The server only adds light help: counter-battery fire, "
                          "rallies, lone batteries pulled back, and the in-game reflexes (facing, safety)."),
             ("Full staff", "The model gives the orders and the server also does all the staff work "
                            "(assaults, relief, cover, cohesion, routes...). Helps weaker models most."),
             ("LLM only", "The model commands alone; the server only checks its orders. To measure what a "
                          "model can do by itself.")]
    if old_value(old, None, "llm_only", False):
        cur = 3
    elif old_value(old, None, "llm_plus", True):
        cur = 1
    else:
        cur = 2
    m = ask_choice("How much help does the model get from the server?", modes, cur)
    llm_plus, llm_only = (True, False) if m == 0 else ((False, False) if m == 1 else (False, True))

    d = ask_choice("Who fights the battle?",
                   [("The AI model", "The model commands the AI army (normal play)."),
                    ("Watch only (dry run)", "The model's orders are only shown and logged; the game's own "
                                             "AI fights. To read what the model would do.")],
                   2 if old_value(old, None, "dry_run", False) else 1)

    temps = [("Balanced", None, "The mod's default settings."),
             ("Careful", 0.3, "Attacks only with clear odds, falls back earlier."),
             ("Aggressive", 0.8, "Attacks sooner, charges more, accepts more losses."),
             ("Random", "random", "A new general with his own temperament for every battle.")]
    cur_a = old_value(old, "doctrine", "aggressiveness", None)
    if not any(t[1] == cur_a for t in temps):
        temps.insert(0, ("Keep the current setting", cur_a, "aggressiveness %s, set by hand in config.json." % cur_a))
    default = next((i for i, t in enumerate(temps, 1) if t[1] == cur_a), 1)
    t = ask_choice("Temperament of the AI general",
                   [(label, desc) for label, _, desc in temps], default)
    return [(None, "llm_plus", llm_plus), (None, "llm_only", llm_only), (None, "dry_run", d == 1),
            ("doctrine", "aggressiveness", temps[t][1])]


def configure(install_dir, backup_root, old, backup=True):
    cfg_path = os.path.join(install_dir, "config.json")
    with open(cfg_path, "r", encoding="utf-8-sig") as fh:
        text = fh.read()
    changes = choose_backend(old) + choose_options(old)
    new_text = update_config_text(text, changes)
    if new_text != text:
        if backup:
            backup_file(cfg_path, backup_root, "config.json")
        write_text(cfg_path, new_text)
    for block, key, value in changes:
        if "key" not in key:
            log("config %s%s = %r" % (block + "." if block else "", key, value))
    ok("Settings saved in %s" % cfg_path)
    return changes


# --------------------------------------------------------------------------- launchers

def bat_encoding():
    """cmd.exe reads .bat files in the console's OEM code page (850 in France...)."""
    if IS_WINDOWS:
        try:
            import ctypes
            return "cp%d" % ctypes.windll.kernel32.GetOEMCP()
        except Exception:
            pass
    return "cp850"


def write_bat(path, body):
    """Write a .bat with CRLF line ends in the OEM code page; UTF-8 + chcp 65001 if a path does not fit."""
    text = "@echo off\r\n" + body.replace("\r\n", "\n").replace("\n", "\r\n")
    enc = bat_encoding()
    try:
        data = text.encode(enc)
    except (UnicodeEncodeError, LookupError):
        data = ("@echo off\r\nchcp 65001 >nul\r\n" + text[len("@echo off\r\n"):]).encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(data)


def make_launchers(install_dir, python, game_dll):
    tools = os.path.join(install_dir, "tools")
    os.makedirs(tools, exist_ok=True)
    shutil.copy2(os.path.abspath(__file__), os.path.join(tools, "ugcw_setup.py"))
    wiz = '"%s" -I "%%~dp0tools\\ugcw_setup.py" --install-dir "%%~dp0."' % python
    write_bat(os.path.join(install_dir, "Start UGCW AI server.bat"),
              'title UGCW Battle AI - planner server\n'
              'cd /d "%%~dp0"\n'
              'echo Keep this window open while you play. Close it to stop the AI.\n'
              'echo.\n'
              '"%s" planner_server.py %%*\n'
              'echo.\n'
              'echo The server has stopped. Press any key to close this window.\n'
              'pause >nul\n' % python)
    write_bat(os.path.join(install_dir, "Show last battle log.bat"),
              'cd /d "%%~dp0"\n"%s" show_log.py %%*\npause\n' % python)
    write_bat(os.path.join(install_dir, "Change model or options.bat"),
              '%s --reconfigure\npause\n' % wiz)
    write_bat(os.path.join(install_dir, "Reinstall mod DLL (after a Steam update).bat"),
              '%s --reapply-dll\npause\n' % wiz)
    write_bat(os.path.join(install_dir, "Restore original game DLL (mod off).bat"),
              '%s --restore-dll\npause\n' % wiz)
    ok("Shortcuts created in %s" % install_dir)


def desktop_shortcut(install_dir):
    if not IS_WINDOWS:
        return
    env = dict(os.environ, UGCW_TARGET=os.path.join(install_dir, "Start UGCW AI server.bat"), UGCW_WD=install_dir)
    ps = ("$d=[Environment]::GetFolderPath('Desktop');"
          "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'UGCW AI server.lnk'));"
          "$s.TargetPath=$env:UGCW_TARGET;$s.WorkingDirectory=$env:UGCW_WD;"
          "$s.Description='Start the UGCW Battle AI planner server';$s.Save()")
    code, out = run_quiet(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], 60, env=env)
    if code == 0:
        ok("Desktop shortcut 'UGCW AI server' created.")
    else:
        warn("Could not create the desktop shortcut: %s" % out.strip()[:200])


# --------------------------------------------------------------------------- install folder

def server_running():
    try:
        with socket.create_connection(("127.0.0.1", SERVER_PORT), timeout=0.5):
            return True
    except OSError:
        return False


def choose_install_dir(default):
    say("  The AI's planner server goes into its own folder. Logs and battle reports are kept there too.")
    while True:
        path = os.path.normpath(os.path.expandvars(ask("Install folder", default)))
        if os.path.isdir(path) and os.listdir(path) and not os.path.exists(os.path.join(path, "planner_server.py")):
            warn("This folder is not empty and holds no earlier UGCW AI install.")
            if not ask_yes_no("Use it anyway?", False):
                continue
        try:
            os.makedirs(path, exist_ok=True)
            probe = os.path.join(path, ".write-test")
            write_text(probe, "ok")
            os.remove(probe)  # our own probe file, created just above
            return path
        except OSError as e:
            warn("Cannot write in %s (%s). Choose another folder." % (path, e))


def save_info(install_dir, info):
    write_text(os.path.join(install_dir, INFO_FILE), json.dumps(info, indent=2, ensure_ascii=False) + "\n")


def flush_log(install_dir):
    if install_dir and os.path.isdir(install_dir):
        try:
            with open(os.path.join(install_dir, "install-log.txt"), "a", encoding="utf-8") as fh:
                fh.write("\n--- %s, setup %s, Python %s ---\n" % (STAMP, MOD_VERSION, sys.version.split()[0]))
                fh.write("\n".join(_log_lines) + "\n")
        except OSError:
            pass


# --------------------------------------------------------------------------- flows

def banner():
    print()
    print("  " + "=" * 66)
    print("   UGCW BATTLE AI %s - setup" % MOD_VERSION)
    print("   An LLM commands the AI army in Ultimate General: Civil War")
    print("  " + "=" * 66)
    log("setup %s, python %s at %s, os %s" % (MOD_VERSION, sys.version.split()[0], sys.executable, os.name))


def full_install(args):
    package = os.path.abspath(args.package)
    server_src = os.path.join(package, "server")
    mod_dll = os.path.join(package, "game-dll", DLL_NAME)
    if not (os.path.isfile(os.path.join(server_src, "planner_server.py")) and os.path.isfile(mod_dll)):
        warn("The mod files were not found in %s. Extract the whole ZIP and try again." % package)
        return 1
    say()
    say("  This setup will:")
    say("    1. find the game and back up its original Assembly-CSharp.dll")
    say("    2. install the modded DLL (the plugin that talks to the AI)")
    say("    3. install the AI's planner server in a folder of your choice")
    say("    4. let you choose the model and the main options")
    say("    5. create shortcuts to start the AI, change options or remove the mod")
    say("  Close the game before you continue.")
    if not ask_yes_no("Continue?", True):
        return 1
    total = 5

    step(1, total, "Find the game")
    game_dll = choose_game_dll(args.game_dir)

    step(2, total, "Choose the install folder")
    prev_dir = None
    for d in (args.install_dir, DEFAULT_INSTALL_DIR):
        if d and os.path.exists(os.path.join(d, INFO_FILE)):
            prev_dir = d
            break
    install_dir = choose_install_dir(args.install_dir or prev_dir or DEFAULT_INSTALL_DIR)
    backup_root = os.path.join(install_dir, "backup-" + STAMP)
    old = read_json(os.path.join(install_dir, "config.json"))
    if old is not None:
        say("  An earlier install was found: it will be upgraded. Your logs, reports and scoreboard stay,")
        say("  and every file that changes is copied first into %s" % backup_root)
    if server_running():
        warn("A planner server is running (port %d). Close its window before going on." % SERVER_PORT)
        pause("Press Enter once it is closed...")

    step(3, total, "Install the mod")
    if not install_dll(game_dll, mod_dll, backup_root):
        warn("The game DLL was not changed. Setup stopped.")
        flush_log(install_dir)
        return 1
    copy_tree_safely(server_src, install_dir, backup_root)
    copy_tree_safely(os.path.join(package, "game-dll"), os.path.join(install_dir, "game-dll"), backup_root)
    os.makedirs(os.path.join(install_dir, "docs"), exist_ok=True)
    for name in DOC_FILES:
        src = os.path.join(package, name)
        if os.path.isfile(src):
            dst = os.path.join(install_dir, "docs", name)
            if os.path.exists(dst) and file_hash(dst) != file_hash(src):
                backup_file(dst, backup_root, os.path.join("docs", name))
            shutil.copy2(src, dst)
    if os.path.isdir(os.path.join(package, "docs")):
        copy_tree_safely(os.path.join(package, "docs"), os.path.join(install_dir, "docs"), backup_root)
    ok("Planner server installed in %s" % install_dir)
    if old is not None:
        say("  config.json comes from the new release; your previous one is in the backup folder.")
        say("  The questions below start from your previous choices.")

    step(4, total, "Choose the model and the options")
    # The fresh config.json of the release needs no backup (the user's old one was saved by the copy).
    configure(install_dir, backup_root, old, backup=False)

    step(5, total, "Shortcuts")
    python = os.path.abspath(sys.executable)
    make_launchers(install_dir, python, game_dll)
    if IS_WINDOWS and ask_yes_no("Put a shortcut to start the AI on your desktop?", True):
        desktop_shortcut(install_dir)
    save_info(install_dir, {"version": MOD_VERSION, "installed_at": STAMP, "python": python,
                            "game_dir": game_dir_from_dll(game_dll), "game_dll": game_dll})
    if os.path.isdir(backup_root):
        say("  Files replaced by this install were saved in %s" % backup_root)

    print()
    print("=" * 70)
    print("  DONE. How to play:")
    print("=" * 70)
    say("   1. Start the AI: double-click 'Start UGCW AI server' (desktop or install folder).")
    say("      Its window prints 'Waiting for the game on 127.0.0.1:%d'. Keep it open." % SERVER_PORT)
    say("   2. Start the game and load a battle. The window prints 'Game connected'.")
    say("   3. In battle: F6 shows the AI's reasoning, F8 pauses the AI, F9 hands the AI's units")
    say("      over from the game's AI.")
    say("   Change the model or the options later: 'Change model or options.bat'.")
    say("   After a Steam update of the game: 'Reinstall mod DLL (after a Steam update).bat'.")
    say("   Back to the normal game: 'Restore original game DLL (mod off).bat'.")
    say("   Help and bug reports: J&P Discord, https://discord.gg/NmHUGvq")
    say("   (attach the server window's text and the logs and reports folders).")
    flush_log(install_dir)
    if IS_WINDOWS and ask_yes_no("Start the AI server now?", True):
        new_console(["cmd", "/c", os.path.join(install_dir, "Start UGCW AI server.bat")])
    if IS_WINDOWS and ask_yes_no("Open the install folder?", False):
        os.startfile(install_dir)
    return 0


def load_install(args):
    install_dir = os.path.abspath(args.install_dir or DEFAULT_INSTALL_DIR)
    info = read_json(os.path.join(install_dir, INFO_FILE))
    if not info:
        warn("No UGCW AI install found in %s (missing %s). Run INSTALL.bat first." % (install_dir, INFO_FILE))
        return None, None
    return install_dir, info


def game_dll_from_info(info):
    dll = info.get("game_dll")
    if dll and os.path.isfile(dll):
        return dll
    warn("The game was not found where it was at install time.")
    return choose_game_dll(info.get("game_dir"))


def reconfigure(args):
    install_dir, info = load_install(args)
    if not install_dir:
        return 1
    if server_running():
        warn("The planner server is running: the new settings apply after you restart it.")
    backup_root = os.path.join(install_dir, "backup-" + STAMP)
    configure(install_dir, backup_root, read_json(os.path.join(install_dir, "config.json")))
    say("  Restart 'Start UGCW AI server' for the changes to take effect.")
    flush_log(install_dir)
    return 0


def reapply_dll(args):
    install_dir, info = load_install(args)
    if not install_dir:
        return 1
    game_dll = game_dll_from_info(info)
    done = install_dll(game_dll, os.path.join(install_dir, "game-dll", DLL_NAME),
                       os.path.join(install_dir, "backup-" + STAMP))
    if done:
        warn("If the game was updated, this modded DLL may not match the new game version. If the game")
        warn("misbehaves, restore the original DLL and wait for an updated release of the mod.")
    flush_log(install_dir)
    return 0 if done else 1


def restore(args):
    install_dir, info = load_install(args)
    if not install_dir:
        return 1
    done = restore_dll(game_dll_from_info(info))
    if done:
        say("  To play with the AI again: 'Reinstall mod DLL (after a Steam update).bat'.")
    flush_log(install_dir)
    return 0 if done else 1


def main(argv=None):
    p = argparse.ArgumentParser(description="UGCW Battle AI setup")
    p.add_argument("--package", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."),
                   help="root folder of the release package (server, game-dll, docs)")
    p.add_argument("--install-dir", help="install folder of the planner server")
    p.add_argument("--game-dir", help="game folder (skips the automatic search)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--reconfigure", action="store_true")
    g.add_argument("--reapply-dll", action="store_true")
    g.add_argument("--restore-dll", action="store_true")
    args = p.parse_args(argv)
    banner()
    try:
        if args.reconfigure:
            return reconfigure(args)
        if args.reapply_dll:
            return reapply_dll(args)
        if args.restore_dll:
            return restore(args)
        return full_install(args)
    except KeyboardInterrupt:
        print()
        warn("Setup cancelled.")
        return 1
    except Exception as e:
        log("crash: %r" % e)
        warn("Unexpected error: %s" % e)
        warn("Please report it on the J&P Discord with the text of this window.")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
