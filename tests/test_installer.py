"""Installer tests: config.json edits keep the file's layout, the game DLL is backed up once and never lost,
and the release package builds with the expected layout. No game, no model, no network."""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "installer"))

import setup_wizard as wiz  # noqa: E402
import build_package  # noqa: E402

MODDED = b"MZ fake assembly with UgcwAi classes"


class ConfigEditTest(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "server", "config.json"), encoding="utf-8-sig") as fh:
            self.text = fh.read()

    def test_only_the_changed_lines_move(self):
        changes = [(None, "backend", "ollama"), (None, "dry_run", True), ("ollama", "model", "qwen3:14b"),
                   ("openai_compatible", "api_key", 'k"ey\\x'), ("doctrine", "aggressiveness", "random"),
                   ("economy", "min_call_gap_s", 240)]
        new = wiz.update_config_text(self.text, changes)
        cfg = json.loads(new)
        self.assertEqual(cfg["backend"], "ollama")
        self.assertIs(cfg["dry_run"], True)
        self.assertEqual(cfg["ollama"]["model"], "qwen3:14b")
        self.assertEqual(cfg["openai_compatible"]["api_key"], 'k"ey\\x')
        self.assertEqual(cfg["doctrine"]["aggressiveness"], "random")
        self.assertEqual(cfg["economy"]["min_call_gap_s"], 240)
        old_lines, new_lines = self.text.split("\n"), new.split("\n")
        self.assertEqual(len(old_lines), len(new_lines))
        self.assertEqual(sum(a != b for a, b in zip(old_lines, new_lines)), len(changes))

    def test_unknown_key_falls_back_to_a_json_dump(self):
        with redirect_stdout(io.StringIO()):
            new = wiz.update_config_text(self.text, [("no_such_block", "x", 1)])
        self.assertEqual(json.loads(new)["no_such_block"], {"x": 1})


class DllTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.managed = os.path.join(self.tmp, "Game", "UGCW_Data", "Managed")
        os.makedirs(self.managed)
        self.game_dll = os.path.join(self.managed, "Assembly-CSharp.dll")
        with open(self.game_dll, "wb") as fh:
            fh.write(b"MZ original game assembly")
        self.mod_dll = os.path.join(self.tmp, "mod.dll")
        with open(self.mod_dll, "wb") as fh:
            fh.write(MODDED)
        self.backup = os.path.join(self.tmp, "backup")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def read(self, path):
        with open(path, "rb") as fh:
            return fh.read()

    def test_game_folder_is_found_from_any_level(self):
        for folder in (os.path.join(self.tmp, "Game"), os.path.join(self.tmp, "Game", "UGCW_Data"), self.managed):
            self.assertEqual(wiz.find_managed_dll(folder), self.game_dll)

    def test_game_running_reads_tasklist_in_the_oem_code_page(self):
        # French Windows: "Information : aucune tâche en service ne correspond aux critères spécifiés." in cp850,
        # with 0xFF (non-breaking space) bytes that are not valid UTF-8.
        none = "Information\xa0: aucune tâche en service ne correspond aux critères spécifiés.\r\n".encode("cp850")
        found = "UGCW.exe                     12345 Console                    1   1\xa0234\xa0567 Ko\r\n".encode("cp850")
        self.assertIn(b"\xff", none)
        for raw, expected in ((none, False), (found, True), (None, False)):
            fake = mock.Mock(return_value=mock.Mock(stdout=raw))
            with mock.patch.object(wiz, "IS_WINDOWS", True), mock.patch.object(wiz, "bat_encoding", return_value="cp850"), \
                    mock.patch.object(wiz.subprocess, "run", fake):
                self.assertIs(wiz.game_running(self.game_dll), expected)
            self.assertNotIn("text", fake.call_args.kwargs)

    def test_install_backs_up_once_then_restore(self):
        with redirect_stdout(io.StringIO()):
            self.assertTrue(wiz.install_dll(self.game_dll, self.mod_dll, self.backup))
            self.assertTrue(wiz.install_dll(self.game_dll, self.mod_dll, self.backup))  # again: nothing changes
        self.assertEqual(self.read(self.game_dll), MODDED)
        self.assertEqual(self.read(self.game_dll + ".original"), b"MZ original game assembly")
        with redirect_stdout(io.StringIO()):
            self.assertTrue(wiz.restore_dll(self.game_dll))
        self.assertEqual(self.read(self.game_dll), b"MZ original game assembly")
        self.assertTrue(os.path.exists(self.game_dll + ".original"))

    def test_game_update_keeps_the_old_backup(self):
        with redirect_stdout(io.StringIO()):
            wiz.install_dll(self.game_dll, self.mod_dll, self.backup)
        with open(self.game_dll, "wb") as fh:  # Steam restored a newer original
            fh.write(b"MZ updated game assembly")
        with redirect_stdout(io.StringIO()):
            self.assertTrue(wiz.install_dll(self.game_dll, self.mod_dll, self.backup))
        self.assertEqual(self.read(self.game_dll + ".original"), b"MZ updated game assembly")
        kept = [f for f in os.listdir(self.managed) if f.startswith("Assembly-CSharp.dll.original.")]
        self.assertEqual(len(kept), 1)
        self.assertEqual(self.read(os.path.join(self.managed, kept[0])), b"MZ original game assembly")


class PackageTest(unittest.TestCase):
    def test_package_layout(self):
        tmp = tempfile.mkdtemp()
        try:
            dll = os.path.join(tmp, "Assembly-CSharp.dll")
            with open(dll, "wb") as fh:
                fh.write(MODDED)
            with redirect_stdout(io.StringIO()):
                pkg, zip_path = build_package.build(dll, os.path.join(tmp, "dist"))
            version = build_package.read_version()
            self.assertEqual(os.path.basename(pkg), "ugcw-battle-ai-v" + version)
            for rel in ("INSTALL.bat", "HOW_TO_INSTALL.txt", "START_HERE.txt", "readme.txt", "CONFIGURATION.md",
                        "PLUGIN_INSTALL.txt", "LICENSE", "server/planner_server.py", "server/config.json",
                        "plugin-source/Bootstrap.cs", "game-dll/Assembly-CSharp.dll", "installer/setup_wizard.py"):
                self.assertTrue(os.path.isfile(os.path.join(pkg, rel)), rel)
            with open(os.path.join(pkg, "INSTALL.bat"), "rb") as fh:
                bat = fh.read()
            self.assertNotIn(b"\n", bat.replace(b"\r\n", b""))  # CRLF only
            with open(os.path.join(pkg, "HOW_TO_INSTALL.txt"), encoding="ascii") as fh:
                self.assertNotIn("@VERSION@", fh.read())
            with open(os.path.join(pkg, "installer", "setup_wizard.py"), encoding="utf-8") as fh:
                self.assertIn('MOD_VERSION = "%s"' % version, fh.read())
            with zipfile.ZipFile(zip_path) as z:
                self.assertIn("ugcw-battle-ai-v%s/game-dll/Assembly-CSharp.dll" % version, z.namelist())
        finally:
            shutil.rmtree(tmp)

    def test_refuses_an_unmodded_dll(self):
        tmp = tempfile.mkdtemp()
        try:
            dll = os.path.join(tmp, "Assembly-CSharp.dll")
            with open(dll, "wb") as fh:
                fh.write(b"MZ original game assembly")
            with self.assertRaises(SystemExit):
                build_package.build(dll, os.path.join(tmp, "dist"))
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
