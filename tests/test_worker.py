import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dotkeep as d


class Worker(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.state = self.root / "state"
        self.state.mkdir()
        self.vault = self.state / "local"
        self.key = self.state / "recovery.key"
        patcher = patch.multiple(d, HOME=self.home, STATE=self.state, KEY=self.key)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.apps = {
            "native": ["kitty", "tmux"],
            "foreign": ["my-tool"],
            "shell": "zsh",
            "explicit": ["kitty", "my-tool"],
            "workflow": ["kitty", "tmux"],
            "flatpak": [],
        }
        self.wall = self.home / "Projects/desktop/backgrounds/blue.png"
        d.write(self.wall, b"sample wallpaper")
        self.info = {"theme": "sea", "background": str(self.wall), "plugins": 1, "stickers": 1}
        for name, value in [("desktop", self.info), ("inventory", self.apps)]:
            mock = patch.object(d, name, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)
        self.marker = os.urandom(24).hex().encode()
        d.write(self.home / ".zshrc", self.marker)
        d.write(self.home / ".config/kitty/kitty.conf", str(self.home / "assets").encode())
        d.write(self.home / ".config/hypr/monitors.lua", b"device")
        d.write(self.home / ".config/omarchy/plugins/sample/.git/config", b"repo")
        d.write(self.home / ".config/omarchy/plugins/sample/.env", b"secret")
        d.write(self.home / ".config/omarchy/plugins/sample/plugin.sh", b"script", 0o755)
        d.write(self.home / ".ssh/key", b"private")
        theme = self.home / ".config/omarchy/themes/sea"
        theme.mkdir(parents=True)
        (theme / "backgrounds").symlink_to(self.wall.parent)
        (theme / "bad").symlink_to(self.home / ".ssh/key")
        d.unlock("", True)

    def test_encrypted_backup_restore_and_conflicts(self):
        profile = d.snapshot(self.vault)
        self.assertEqual(profile["skipped"], [".config/omarchy/themes/sea/bad"])
        self.assertEqual(self.key.stat().st_mode & 0o777, 0o600)
        other = self.root / "new/user"
        d.write(other / ".zshrc", b"keep")
        plan = d.restore(self.vault, "latest", other, False, False)
        self.assertIn(".zshrc", plan["paths"])
        self.assertEqual((other / ".zshrc").read_bytes(), b"keep")
        report = d.restore(self.vault, "latest", other, False, True)
        self.assertEqual((Path(report["originals"]) / ".zshrc").read_bytes(), b"keep")
        self.assertEqual((other / ".zshrc").read_bytes(), self.marker)
        self.assertEqual((other / ".config/kitty/kitty.conf").read_text(), str(other / "assets"))
        self.assertEqual(
            (other / ".config/omarchy/themes/sea/backgrounds/blue.png").read_bytes(), self.wall.read_bytes()
        )
        self.assertTrue(os.access(other / ".config/omarchy/plugins/sample/plugin.sh", os.X_OK))
        for name in (
            ".ssh/key",
            ".config/omarchy/plugins/sample/.env",
            ".config/omarchy/plugins/sample/.git/config",
            ".config/hypr/monitors.lua",
        ):
            self.assertFalse((other / name).exists())
        self.assertEqual(d.restore(self.vault, "latest", other, False, False)["changed"], 0)
        self.assertEqual(d.restore(self.vault, "latest", other, True, False)["changed"], 1)
        d.write(self.key, b"incorrect")
        with self.assertRaises(RuntimeError):
            d.saved(self.vault, "latest")

    def test_latest_spans_paths_and_timezones(self):
        samples = [
            {"time": "2027-01-01T21:00:00+05:45", "id": "first"},
            {"time": "2027-01-01T16:00:00Z", "id": "last"},
            {"time": "2027-01-01T20:59:59+05:30", "id": "second"},
        ]
        with patch.object(d, "restic", return_value=json.dumps(samples)):
            self.assertEqual(d.latest_id(self.vault), "last")

    def test_path_checks(self):
        self.assertFalse(d.allowed(Path(".config/kitty/../../.ssh/key")))
        self.assertFalse(d.allowed(Path("/etc/passwd")))
        self.assertFalse(d.safe_link(Path(".config/kitty/config"), "/etc/shadow", self.home))
        outside = self.root / "outside"
        outside.mkdir()
        (self.home / ".config/zsh").symlink_to(outside)
        with self.assertRaises(ValueError):
            d.guard(self.home, Path(".config/zsh/module.zsh"))
        with self.assertRaises(ValueError):
            d.github("me/../bad", False)

    def test_only_missing_apps(self):
        with patch.object(d, "run", return_value="kitty"):
            self.assertEqual(d.app_plan({"apps": self.apps}, False)["native"], ["tmux"])
            self.assertEqual(d.app_plan({"apps": self.apps}, False)["foreign"], [])
            self.assertEqual(d.app_plan({"apps": self.apps}, True)["foreign"], ["my-tool"])

    def test_refuse_public(self):
        with patch.object(d, "run", return_value='{"private":false}'), self.assertRaises(ValueError):
            d.privacy("me/backup")

    def test_repository_input(self):
        for value in (
            "me/backup",
            " https://github.com/me/backup/ ",
            "https://github.com/me/backup.git",
            "git@github.com:me/backup.git",
            "ssh://git@github.com/me/backup.git",
        ):
            with self.subTest(value=value):
                self.assertEqual(d.repository_name(value), "me/backup")
        for value in (
            "https://github.com.example.org/me/backup",
            "https://github.com/me/backup/tree/main",
            "https://example@github.com/me/backup",
            "https://github.com/../backup",
            "https://github.com/me/backup?token=example",
            "https://github.com/me/",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                d.repository_name(value)

    def test_create_existing_repository_stops_before_upload(self):
        with patch.object(d, "run", side_effect=RuntimeError("Name already exists")) as command:
            with self.assertRaisesRegex(ValueError, "uncheck Create"):
                d.github("https://github.com/me/backup", True)
            self.assertEqual(command.call_count, 1)
            self.assertEqual(command.call_args.args, ("gh", "repo", "create", "me/backup", "--private"))

    def test_upload_reports_bytes_even_when_object_count_is_misleading(self):
        log = (
            "Counting objects: 100% (50/50), done.\r"
            "Writing objects:  90% (45/50), 2.50 MiB | 512.00 KiB/s\r"
            "Writing objects: 100% (50/50), 1.25 GiB | 4.50 MiB/s, done.\n"
            "remote: rejected by server\n"
        )
        cmd = [sys.executable, "-c", f"import sys; sys.stderr.write({log!r}); sys.exit(1)"]
        total = 1300 * 1024**2
        with patch.object(d, "progress") as event:
            with self.assertRaisesRegex(RuntimeError, "rejected by server"):
                d.push_stream(cmd, self.root, os.environ, total)
            event.assert_any_call("upload", sent=2621440, total=total, speed=524288)
            event.assert_called_with("confirm", sent=1342177280, total=total, speed=4718592)

    def test_git_round_trip(self):
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "--bare", "-b", "main", "-q", remote], check=True)
        original = d.git

        def local_git(vault, *args, **kwargs):
            local = [str(remote) if a == "https://github.com/me/backup.git" else a for a in args]
            return original(vault, *local, **kwargs)

        with patch.object(d, "git", local_git), patch.object(d, "privacy", return_value="main"):
            sizes = []
            for value in ("https://github.com/me/backup", "me/backup"):
                repo, vault, url, branch = d.github(value, False)
                self.assertEqual(repo, "me/backup")
                if sizes:
                    self.assertEqual(d.pending_bytes(vault), 0)
                d.snapshot(vault)
                d.write(vault / "app/.dotkeep/recovery.key", self.key.read_bytes())
                with patch.object(d, "progress") as event:
                    self.assertGreater(d.publish(vault, repo, url, branch), 0)
                    self.assertEqual(event.call_args.args, ("confirm",))
                    sizes.append(event.call_args.kwargs["total"])
            self.assertLess(sizes[1], sizes[0])
            shutil.rmtree(vault)
            _, restored, _, _ = d.github("git@github.com:me/backup.git", False)
            self.assertEqual(d.saved(restored, "latest")["desktop"], self.info)
            self.assertEqual(len(json.loads(d.restic(restored, "snapshots", "--json"))), 2)
            self.assertTrue((restored / "app/bin/dotkeep").is_file())
            for path in restored.rglob("*"):
                if path.is_file():
                    self.assertNotIn(self.key.read_bytes().strip(), path.read_bytes())
                    self.assertNotIn(self.marker, path.read_bytes())


if __name__ == "__main__":
    unittest.main()
