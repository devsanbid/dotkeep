#!/usr/bin/python3
"""Dotkeep's headless worker. The GUI uses the same commands as the terminal."""

import argparse
import fcntl
import getpass
import json
import os
import pwd
import re
import secrets
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
STATE = Path(os.environ.get("DOTKEEP_HOME", ROOT / ".dotkeep")).absolute()
KEY = STATE / "recovery.key"
CURRENT = ".local/state/omarchy/current"
OM = ".config/omarchy"
# Never walk the entire home, .config or Omarchy state (clipboard, accounts, etc).
CONFIGS = [
    "omarchy/themes",
    "omarchy/backgrounds",
    "omarchy/plugins",
    "omarchy/hooks",
    "omarchy/extensions",
    "omarchy/bin",
    "omarchy/branding",
    "omarchy/defaults",
    "omarchy/themed",
    "omarchy/shell.json",
    "omarchy/shell.toml",
    "omarchy/language",
    "omarchy/nap/config.json",
    "omarchy/themebook.json",
    "omarchy/wallpaper-engine.json",
    "omarchy/omacontrol.json",
    "omarchy/spotlight.json",
    "omarchy/audio-control.json",
    "omarchy/audio-preferences.json",
    "omarchy/dynamic-island.json",
    "omarchy/key-visualizer.json",
    "omarchy/keystroke.json",
    "omarchy/island.json",
    "omarchy/mouse-mark.json",
    "omarchy/sandman.json",
    "omarchy/battery-fresh.json",
    "omacale/settings.json",
    "omarchy-undercover/settings.conf",
    "hypr",
    "waybar",
    "uwsm/env.d",
    "xdg-terminals.list",
    "mimeapps.list",
    "hyprland-mimeapps.list",
    "gtk-3.0/settings.ini",
    "gtk-3.0/gtk.css",
    "gtk-3.0/hyprchroma.css",
    "gtk-4.0/settings.ini",
    "gtk-4.0/gtk.css",
    "gtk-4.0/hyprchroma.css",
    "qt5ct",
    "qt6ct",
    "fontconfig",
    "kitty",
    "ghostty",
    "alacritty",
    "foot",
    "tmux",
    "zsh",
    "starship.toml",
    "fish/config.fish",
    "fish/conf.d",
    "fish/functions",
    "fish/completions",
    "fastfetch",
    "nvim",
    "lazygit/config.yml",
    "lazydocker/config.yml",
    "yazi",
    "eza",
    "btop/btop.conf",
    "btop/themes",
    "cava/config",
    "bat/config",
    "git/config",
    "git/ignore",
    "mise/config.toml",
]
ROOTS = [".config/" + name for name in CONFIGS] + [
    ".zshenv",
    ".zshrc",
    ".zprofile",
    ".zlogin",
    ".bashrc",
    ".bash_profile",
    ".bash_logout",
    ".profile",
    ".XCompose",
    ".gtkrc-2.0",
    ".gitconfig",
    ".tmux.conf",
    ".p10k.zsh",
    ".icons",
    ".themes",
    ".fonts",
    ".local/share/zsh/plugins",
    ".local/share/icons",
    ".local/share/themes",
    ".local/share/fonts",
    ".local/share/hyprchroma",
    ".local/share/fastfetch-atelier",
    ".local/state/omarchy/toggles",
    ".local/bin/refresh-on-power",
    ".local/bin/refresh-on-power-watch",
    ".local/bin/vm-display-sync",
    ".local/bin/replicant",
    ".local/bin/omarchy-undercover",
    ".local/bin/coding-agent",
    "fastfetch-atelier",
]
for editor in ("Code", "Cursor"):
    ROOTS.extend(
        f".config/{editor}/User/{part}" for part in ("settings.json", "keybindings.json", "snippets")
    )
ROOTS += [".config/zed/" + part for part in ("settings.json", "keymap.json", "themes")]
ROOT_PATHS = tuple(map(Path, ROOTS))
HARDWARE = (
    ".config/hypr/monitors.",
    ".config/uwsm/env.d/99-intel-gpu",
    ".local/bin/refresh-on-power",
    ".local/bin/vm-display-sync",
    ".config/omarchy/hooks/post-boot.d/refresh-on-power",
)
PREFS = (
    "cursor-theme",
    "cursor-size",
    "icon-theme",
    "font-name",
    "monospace-font-name",
    "gtk-theme",
    "text-scaling-factor",
    "color-scheme",
)
WORKFLOW = {
    "kitty",
    "tmux",
    "zsh",
    "neovim",
    "starship",
    "fastfetch",
    "zoxide",
    "fzf",
    "bat",
    "eza",
    "ripgrep",
    "fd",
    "jq",
    "imagemagick",
    "git",
    "github-cli",
    "restic",
    "lazygit",
    "lazydocker",
    "yazi",
    "btop",
    "mise",
    "fish",
    "zsh-autosuggestions",
    "zsh-syntax-highlighting",
    "zsh-completions",
    "zsh-history-substring-search",
    "omarchy-zsh",
    "hyprchroma",
    "reversal-icon-theme-git",
    "voxtype-bin",
    "superwhisper-bin",
    "wl-clipboard",
    "unzip",
    "tree-sitter-cli",
    "python-pynvim",
    "ttf-hack",
    "ttf-cascadia-mono-nerd",
    "ttf-cascadia-code-nerd",
    "ttf-nerd-fonts-symbols",
    "ttf-jetbrains-mono-nerd-basic",
    "ttf-meslo-nerd",
    "ttf-iosevka-nerd",
}
IGNORED = {
    ".git",
    ".github",
    ".freebuff",
    ".cache",
    "__pycache__",
    "node_modules",
    ".env",
    "credentials",
    "secrets",
    "history",
    "fish_variables",
    "target",
    "dist",
    ".ssh",
    ".gnupg",
    ".aws",
    ".netrc",
    "id_rsa",
    "id_ed25519",
}
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
PACKAGE = re.compile(r"[a-zA-Z0-9_@+][a-zA-Z0-9_@+.:-]*")
THEME = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*")
STREAM_PROGRESS = False


def progress(stage, **fields):
    if STREAM_PROGRESS:
        print(json.dumps({"progress": {"stage": stage, **fields}}), flush=True)


def run(*args, cwd=None, env=None, codes=(0,), interactive=False):
    result = subprocess.run(
        args,
        check=False,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=not interactive,
        stdin=None if interactive else subprocess.DEVNULL,
    )
    if result.returncode not in codes:
        error = (result.stderr or result.stdout or "").strip()[-900:]
        raise RuntimeError(f"{args[0]} exited {result.returncode}. {error}")
    return (result.stdout or "").strip()


def write(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(".dotkeep-" + secrets.token_hex(10))
    try:
        temp.write_bytes(data)
        temp.chmod(mode & 0o777)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def text(path):
    return path.read_text().strip() if path.is_file() else ""


def inventory():
    installed = set(run("pacman", "-Qq").split())
    essentials = {p for p in installed if p in WORKFLOW or "cursor" in p and p != "cursor-bin"}
    native = set(run("pacman", "-Qqn").split())
    explicit = set(run("pacman", "-Qqe").split())
    desired = explicit | essentials
    flatpaks = []
    if shutil.which("flatpak"):
        for line in run("flatpak", "list", "--app", "--columns=application,origin,installation").splitlines():
            name, origin, scope = line.split("\t")
            flatpaks.append([name, origin, scope])
    return {
        "native": sorted(desired & native),
        "foreign": sorted(desired - native),
        "explicit": sorted(explicit),
        "workflow": sorted(essentials),
        "flatpak": flatpaks,
        "shell": Path(pwd.getpwuid(os.getuid()).pw_shell).name,
    }


def desktop():
    root = HOME / CURRENT
    background = root / "background"
    theme = text(root / "theme.name")
    prefs = {}
    if shutil.which("gsettings"):
        for key in PREFS:
            prefs[key] = run("gsettings", "get", "org.gnome.desktop.interface", key)
    return {
        "theme": theme,
        "background": str(background.resolve()) if background.is_file() else "",
        "themes": len(list((HOME / OM / "themes").glob("*/"))),
        "plugins": sum(not omit(p.parent.name) for p in (HOME / OM / "plugins").glob("*/manifest.json")),
        "stickers": sum(p.is_file() for p in (HOME / "fastfetch-atelier/images").glob("*")),
        "terminal": next(
            (
                s.removesuffix(".desktop")
                for s in text(HOME / ".config/xdg-terminals.list").splitlines()
                if s and not s.startswith("#")
            ),
            "",
        ),
        "prefs": prefs,
        "version": run("omarchy", "version") if shutil.which("omarchy") else "",
    }


def status():
    info, apps = desktop(), inventory()
    return dict(
        **info,
        packages=len(apps["explicit"]),
        flatpaks=len(apps["flatpak"]),
        shell=apps["shell"],
        local=text(STATE / "last-local"),
        remote=text(STATE / "last-remote"),
        repo=text(STATE / "repo"),
        key=KEY.is_file(),
        keyPath=str(KEY),
        components=[
            name
            for name in (".config/nvim", ".config/tmux", ".config/starship.toml", ".config/kitty")
            if (HOME / name).exists()
        ],
    )


def allowed(path):
    return (
        not path.is_absolute()
        and ".." not in path.parts
        and any(path.is_relative_to(root) for root in ROOT_PATHS)
    )


def omit(name):
    return (
        name in IGNORED
        or name.startswith((".env.", ".zcompdump"))
        or ".bak" in name
        or name.endswith(("~", ".lock", ".log", ".pyc", ".pem", ".p12", ".key", ".swp", ".old", ".backup"))
    )


def project_link(path, target):
    # A local development theme may consist entirely of links into a checkout.
    return path.is_relative_to(OM + "/themes") and any(
        target.is_relative_to(HOME / folder) for folder in ("Projects", "dev", "src")
    )


def collect(stage):
    app = inventory()
    info = desktop()
    profile = {
        "format": 1,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "home": str(HOME),
        "apps": app,
        "desktop": info,
        "links": {},
        "skipped": [],
        "installedThemes": [],
    }
    if not info["theme"] or not THEME.fullmatch(info["theme"]):
        raise ValueError("No valid active Omarchy theme. Select a theme before backing up.")
    if not info["background"]:
        raise ValueError("The active wallpaper is missing. Select a wallpaper first.")
    target = stage / "home"
    count = 0

    def visit(source, relative, ancestors=()):
        nonlocal count
        if omit(relative.name):
            return
        if source.is_symlink():
            link = os.readlink(source)
            dest = source.resolve()
            if project_link(relative, dest):
                source = dest
            elif safe_link(relative, link, HOME):
                profile["links"][str(relative)] = link
                return
            else:
                profile["skipped"].append(str(relative))
                return
        if source.is_dir():
            identity = source.resolve()
            if identity in ancestors:
                raise ValueError(f"Link cycle at {relative}")
            if relative.parent == Path(OM + "/themes") and (source / ".git").is_dir():
                profile["installedThemes"].append(relative.name)
            for child in sorted(source.iterdir()):
                visit(child, relative / child.name, (*ancestors, identity))
        elif source.is_file():
            out = target / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, out)
            count += 1
        else:
            profile["skipped"].append(str(relative))

    for root in ROOT_PATHS:
        path = HOME / root
        if STATE.is_relative_to(path.resolve()):
            raise ValueError(f"Move DOTKEEP_HOME outside the backup paths. Conflict at {root}.")
        if path.exists() or path.is_symlink():
            visit(path, root)
    wallpaper = Path(info["background"])
    if wallpaper.suffix.lower() not in (
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".gif",
        ".avif",
        ".mp4",
        ".mov",
        ".webm",
        ".mkv",
        ".m4v",
        ".avi",
    ):
        raise ValueError("Unsupported wallpaper type. Choose an image or video.")
    profile["wallpaper"] = "wallpaper" + wallpaper.suffix.lower()
    shutil.copy2(wallpaper, stage / profile["wallpaper"])
    profile["files"] = count
    write(stage / "profile.json", json.dumps(profile, indent=2).encode())
    return profile


def safe_link(relative, link, home):
    dest = Path(os.path.abspath(home / relative.parent / link))
    if dest.is_relative_to(home):
        local = dest.relative_to(home)
        return allowed(local) or local.is_relative_to(CURRENT)
    return any(
        dest.is_relative_to(prefix) for prefix in ("/usr/share", "/opt/superwhisper/assets/omarchy-plugin")
    )


def restic(vault, *args, cwd=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("RESTIC_")}
    return run(
        "restic",
        "--no-cache",
        "--repo",
        vault / "store",
        "--password-file",
        KEY,
        "--pack-size",
        "16",
        *args,
        env=env,
        cwd=cwd,
    )


def unlock(supplied, new=False):
    if supplied and KEY.exists() and text(KEY) != supplied:
        raise ValueError("A different key is already saved. Use a separate DOTKEEP_HOME.")
    if not KEY.exists():
        if not supplied and not new:
            raise ValueError("Enter your recovery key first.")
        key = supplied or secrets.token_urlsafe(32)
        if len(key) < 20 or any(c.isspace() for c in key):
            raise ValueError("Use the full recovery key, without spaces.")
        write(KEY, (key + "\n").encode())


def snapshot(vault):
    with TemporaryDirectory(dir=STATE) as tmp:
        stage = Path(tmp)
        progress("collect")
        profile = collect(stage)
        progress("encrypt")
        vault.mkdir(parents=True, exist_ok=True)
        if not (vault / "store/config").exists():
            restic(vault, "init")
        restic(vault, "backup", "--host", "dotkeep", "--tag", "omarchy", "--quiet", ".", cwd=stage)
        progress("verify")
        restic(vault, "check")
        return profile


def describe(profile):
    d = profile["desktop"]
    return (
        f"{profile['created']} · {profile['files']} files · {d['theme']} · "
        f"{d['plugins']} plugins · {d['stickers']} stickers"
    )


def saved(vault, snapshot_id):
    if snapshot_id != "latest" and not re.fullmatch("[0-9a-f]{8,64}", snapshot_id):
        raise ValueError("Invalid snapshot ID")
    profile = json.loads(restic(vault, "dump", snapshot_id, "/profile.json"))
    if profile.get("format") != 1 or not THEME.fullmatch(profile["desktop"]["theme"]):
        raise ValueError("Unrecognized Dotkeep snapshot")
    return profile


def portable(data, old, home):
    if old == str(home) or b"\0" in data or len(data) > 4_000_000:
        return data
    return data.replace((old + "/").encode(), (str(home) + "/").encode())


def guard(home, path):
    if not allowed(path) or any(omit(part) for part in path.parts):
        raise ValueError(f"Path outside the restore list: {path}")
    for parent in path.parents:
        if (home / parent).is_symlink():
            raise ValueError(f"Refusing to write through a linked directory: {parent}")


def restore(vault, snapshot_id, home, hardware, apply):
    with TemporaryDirectory(dir=STATE) as tmp:
        stage = Path(tmp)
        restic(vault, "restore", snapshot_id, "--verify", "--target", stage, "--quiet")
        if any(p.is_symlink() for p in stage.rglob("*")):
            raise ValueError("Unexpected symlink in staging area")
        profile = json.loads((stage / "profile.json").read_text())
        info = profile["desktop"]
        if profile.get("format") != 1 or not THEME.fullmatch(info["theme"]):
            raise ValueError("Invalid desktop profile")
        wall = profile["wallpaper"]
        if not re.fullmatch(r"wallpaper\.[a-z0-9]+", wall):
            raise ValueError("Invalid wallpaper")
        base = stage / "home"
        bg = Path(OM) / "backgrounds" / info["theme"] / ("dotkeep-" + wall)
        (base / bg).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stage / wall, base / bg)
        files = {p.relative_to(base): None for p in base.rglob("*") if p.is_file()}
        for name, link in profile["links"].items():
            relative = Path(name)
            old = Path(profile["home"])
            original = Path(os.path.abspath(old / relative.parent / link))
            if not original.is_relative_to(old) and old != home:
                link = str(original)
            else:
                link = portable(link.encode(), profile["home"], home).decode()
            if not safe_link(relative, link, home) or relative in files:
                raise ValueError(f"Invalid link at {name}")
            files[relative] = link
        if sum(v is None for v in files.values()) < profile["files"]:
            raise ValueError("Incomplete snapshot")
        changes, skipped = [], []
        for rel, link in sorted(files.items()):
            if not hardware and str(rel).startswith(HARDWARE):
                skipped.append(str(rel))
                continue
            dst = home / rel
            # The live theme may point into the developer's own checkout.
            # Never write into it, including when applying on the original laptop.
            if any((home / p).is_symlink() and project_link(p, (home / p).resolve()) for p in rel.parents):
                skipped.append(str(rel))
                continue
            guard(home, rel)
            if dst.is_dir() and not dst.is_symlink():
                raise ValueError(f"Directory in place of a file: {rel}")
            if link is not None:
                if dst.is_symlink() and os.readlink(dst) == link:
                    continue
            else:
                src = base / rel
                data = portable(src.read_bytes(), profile["home"], home)
                if (
                    dst.is_file()
                    and dst.read_bytes() == data
                    and (dst.stat().st_mode & 0o777) == (src.stat().st_mode & 0o777)
                ):
                    continue
            changes.append(rel)
        summary = {
            "snapshot": describe(profile),
            "changed": len(changes),
            "skipped": skipped,
            "paths": list(map(str, changes)),
        }
        if not apply:
            return summary
        # Keep original files separate from the repository, including symlinks as links.
        undo = STATE / "undo" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        undo.mkdir(parents=True, mode=0o700)
        for rel in changes:
            dst = home / rel
            if dst.exists() or dst.is_symlink():
                (undo / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, undo / rel, follow_symlinks=False)
        write(undo / "changes.json", json.dumps(summary["paths"]).encode())
        # Keep Omarchy's trust boundary for third-party themes without copying Git history or credentials.
        for name in profile["installedThemes"]:
            if not THEME.fullmatch(name):
                raise ValueError("Invalid installed theme")
            path = Path(OM) / "themes" / name
            guard(home, path)
            if not (home / path).exists():
                (home / path / ".git").mkdir(parents=True)
        for rel in changes:
            guard(home, rel)
            dst = home / rel
            link = files[rel]
            if link is None:
                src = base / rel
                write(dst, portable(src.read_bytes(), profile["home"], home), src.stat().st_mode)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                temp = dst.with_name(".dotkeep-" + secrets.token_hex(10))
                temp.symlink_to(link)
                os.replace(temp, dst)
        if home == HOME:
            try:
                activate(info, home / bg)
            except (RuntimeError, OSError) as e:
                raise RuntimeError(f"Files applied. Originals in {undo}. Desktop refresh failed. {e}") from e
        summary["originals"] = str(undo)
        return summary


def activate(info, bg):
    run("omarchy", "theme", "set", info["theme"])
    run("omarchy", "theme", "bg", "set", bg)
    for key in PREFS:
        if key in info["prefs"]:
            run("gsettings", "set", "org.gnome.desktop.interface", key, info["prefs"][key])
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        run("hyprctl", "reload")
        errors = run("hyprctl", "configerrors")
        if errors:
            raise RuntimeError(errors)


def app_plan(profile, full):
    apps = profile["apps"]
    installed = set(run("pacman", "-Qq").split())
    selection = set(apps["workflow"])
    if full:
        selection.update(apps["explicit"])
    missing = selection - installed
    plan = {group: sorted(missing.intersection(apps[group])) for group in ("native", "foreign")}
    plan["flatpak"] = []
    if full and apps["flatpak"]:
        current = (
            set(run("flatpak", "list", "--app", "--columns=application").split())
            if shutil.which("flatpak")
            else set()
        )
        plan["flatpak"] = [item for item in apps["flatpak"] if item[0] not in current]
    plan["shell"] = apps["shell"] if apps["shell"] != Path(pwd.getpwuid(os.getuid()).pw_shell).name else ""
    return plan


def install(plan):
    def ask(question):
        return input(question + " [y/N] ").strip().lower() == "y"

    def packages(names):
        if not all(PACKAGE.fullmatch(p) for p in names):
            raise ValueError("Invalid package name")
        print(" ".join(names))
        excluded = input("Names to skip (space-separated, Enter keeps all): ").split()
        return [p for p in names if p not in excluded]

    failures = []
    for group, command in (("native", ["sudo", "pacman"]), ("foreign", ["yay"])):
        if not plan[group]:
            continue
        print(
            "\nArch repositories"
            if group == "native"
            else "\nForeign packages. Check AUR names and builds carefully."
        )
        names = packages(plan[group])
        if not names or not ask(f"Install {len(names)} packages with {command[-1]}?"):
            continue
        if subprocess.call([*command, "-S", "--needed", "--", *names]):
            failures.append(group)
    for name, origin, scope in plan["flatpak"]:
        if not all(PACKAGE.fullmatch(p) for p in (name, origin)) or scope not in ("user", "system"):
            raise ValueError("Invalid Flatpak reference")
        if not ask(f"Install {name} from {origin} ({scope})?"):
            continue
        if subprocess.call(["flatpak", "install", "--" + scope, origin, name]):
            failures.append(name)
    shell = plan["shell"]
    if shell in ("zsh", "bash", "fish") and ask(f"Set your login shell to {shell}?"):
        run("chsh", "-s", "/usr/bin/" + shell, interactive=True)
    if failures:
        raise RuntimeError("Could not install " + ", ".join(failures))
    print("Finished. Sign in again after changing your login shell.")


def git(vault, *args, codes=(0,), transfer_size=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GH_HOST="github.com")
    command = [
        "git",
        "-c",
        "credential.helper=",
        "-c",
        "credential.helper=!gh auth git-credential",
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "commit.gpgSign=false",
        "-c",
        "user.name=Dotkeep",
        "-c",
        "user.email=dotkeep@localhost",
        *args,
    ]
    if transfer_size is not None:
        return push_stream(command, vault, env, transfer_size)
    return run(*command, cwd=vault, env=env, codes=codes)


def pending_bytes(vault):
    # Only count objects absent from the fetched branch, including any earlier
    # unpushed commits. Pack compression makes this an estimate.
    remote = git(vault, "rev-parse", "--verify", "--quiet", "FETCH_HEAD", codes=(0, 1))
    revisions = ["HEAD"] + (["^" + remote] if remote else [])
    ids = git(vault, "rev-list", "--objects", "--no-object-names", *revisions)
    if not ids:
        return 0
    result = subprocess.run(
        ["git", "cat-file", "--batch-check=%(objectsize)"],
        cwd=vault,
        text=True,
        input=ids + "\n",
        capture_output=True,
        check=False,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    )
    return sum(map(int, result.stdout.split())) if result.returncode == 0 else 0


TRANSFER = re.compile(
    r"^Writing objects: +\d+% +\(\d+/\d+\), +([\d.]+) (bytes|[KMGT]iB)"
    r"(?: +\| +([\d.]+) (bytes|[KMGT]iB)/s)?"
)


def git_bytes(amount, unit):
    return round(float(amount) * 1024 ** ("bytes", "KiB", "MiB", "GiB", "TiB").index(unit))


def push_stream(command, vault, env, total):
    # Git's percentage counts objects. A tiny tree and a large encrypted pack
    # count equally, so the GUI uses its byte counter instead.
    progress("upload", sent=0, total=total)
    tail = ""
    sent = 0
    with subprocess.Popen(
        command,
        cwd=vault,
        env={**env, "LC_ALL": "C"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    ) as proc:
        # Universal newlines split both carriage-return updates and final lines.
        for line in proc.stdout:
            match = TRANSFER.match(line)
            if match:
                amount, unit, rate, rate_unit = match.groups()
                sent = max(sent, git_bytes(amount, unit))
                speed = git_bytes(rate, rate_unit) if rate else 0
                stage = "confirm" if ", done." in line else "upload"
                progress(stage, sent=sent, total=total, speed=speed)
            elif not line.startswith(("Writing objects:", "Counting objects:", "Compressing objects:")):
                tail = (tail + line)[-1500:]
        if proc.wait():
            raise RuntimeError(f"Git push failed. {tail.strip()}")
    return sent


def privacy(repo):
    data = json.loads(
        run(
            "gh",
            "api",
            "--hostname",
            "github.com",
            "repos/" + repo,
            "--jq",
            "{private,full_name,default_branch}",
        )
    )
    if not data["private"] or data["full_name"].lower() != repo.lower():
        raise ValueError("Use a dedicated private github.com repository.")
    return data["default_branch"]


def repository_name(value):
    """Only pass a validated owner/name to gh, Git and the local cache."""
    repo = (
        re.sub(
            r"^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)",
            "",
            value.strip(),
            flags=re.IGNORECASE,
        )
        .removesuffix("/")
        .removesuffix(".git")
    )
    if not REPO.fullmatch(repo) or repo.endswith(".git") or ".." in repo:
        raise ValueError("Enter owner/name or https://github.com/owner/name. Use the repository root.")
    return repo


def github(value, create):
    repo = repository_name(value)
    progress("connect")
    if create:
        try:
            run("gh", "repo", "create", repo, "--private", env=dict(os.environ, GH_HOST="github.com"))
        except RuntimeError as exc:
            if "already exists" not in str(exc).lower():
                raise
            raise ValueError(
                f"{repo} already exists. If this is your empty private repository or Dotkeep backup, "
                "uncheck Create a new private repository and retry."
            ) from exc
    branch = privacy(repo)
    if not THEME.fullmatch(branch):
        raise ValueError("Use a simple default branch name like main.")
    vault = STATE / "github" / repo.lower()
    vault.mkdir(parents=True, exist_ok=True)
    url = "https://github.com/" + repo + ".git"
    if not (vault / ".git").exists():
        git(vault, "init", "-b", branch)
    if git(vault, "ls-remote", "--heads", url, "refs/heads/" + branch):
        git(vault, "fetch", "--no-tags", url, "refs/heads/" + branch)
        listing = git(vault, "ls-tree", "-r", "FETCH_HEAD").splitlines()
        if not any(line.endswith("\tstore/config") for line in listing):
            raise ValueError("This is not a Dotkeep backup. Choose an empty private repository.")
        for line in listing:
            meta, name = line.split("\t", 1)
            if not meta.startswith(("100644 blob ", "100755 blob ")) or not re.fullmatch(
                r"README.md|app/[a-zA-Z0-9_./-]+|store/(config|(?:data/[0-9a-f]{2}|index|keys|snapshots)/[0-9a-f]{64})",
                name,
            ):
                raise ValueError("Unexpected files in the backup repository.")
        # Preserve an unpushed commit after a network failure. Never force push.
        if not git(vault, "branch", "--contains", "FETCH_HEAD", "--list", branch):
            git(vault, "merge", "--ff-only", "FETCH_HEAD")
    return repo, vault, url, branch


def publish(vault, repo, url, branch):
    progress("prepare")
    privacy(repo)
    # The recovery app is copied from a fixed source list. Never add the workspace,
    # recovery key, staging directory or the user's working tree to this index.
    for name in SOURCE:
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError(f"Unexpected source link: {name}")
        write(vault / "app" / name, path.read_bytes(), path.stat().st_mode)
    write(
        vault / "README.md",
        b"# Dotkeep recovery\n\nSee [recovery instructions](app/README.md). "
        b"On Omarchy run `cd app && bin/dotkeep`, select GitHub and enter this repository and your recovery key.\n",
    )
    tracked = ["README.md", *("app/" + name for name in SOURCE), "store/config"]
    for folder in ("data", "index", "keys", "snapshots"):
        for path in (vault / "store" / folder).rglob("*"):
            if path.is_dir():
                continue
            if path.is_symlink() or not re.fullmatch("[a-f0-9]{64}", path.name):
                raise ValueError(f"Unexpected backup file: {path.name}")
            tracked.append(str(path.relative_to(vault)))
    for offset in range(0, len(tracked), 500):
        git(vault, "add", "-f", "--", *tracked[offset : offset + 500])
    git(vault, "commit", "-m", "Back up Omarchy " + datetime.now().date().isoformat())
    return git(
        vault,
        "-c",
        "pack.threads=2",
        "-c",
        "pack.window=0",
        "push",
        "--progress",
        url,
        "HEAD:refs/heads/" + branch,
        transfer_size=pending_bytes(vault),
    )


SOURCE = [
    ".gitignore",
    "CMakeLists.txt",
    "LICENSE",
    "README.md",
    "dotkeep.py",
    "bin/build",
    "bin/test",
    "bin/dotkeep",
    "bin/install",
    "share/dotkeep.desktop",
    "share/dotkeep.svg",
    "share/preview.png",
    "src/main.cpp",
    "src/Main.qml",
    "src/backend.h",
    "src/backend.cpp",
    "src/theme.h",
    "src/theme.cpp",
    "src/translator.h",
    "src/translator.cpp",
    "src/resources.qrc",
    "src/i18n/en.json",
    "src/i18n/da.json",
    "src/i18n/ar.json",
    "tests/dotkeep_tests.cpp",
    "tests/test_worker.py",
]


def latest_id(vault):
    # Each backup runs in a unique staging directory. Restic can return one
    # "latest" per path, so compare instants across every path and timezone.
    entries = json.loads(restic(vault, "snapshots", "--json", "--tag", "omarchy"))
    if not entries:
        raise ValueError("No completed backup in this repository.")
    return max(entries, key=lambda entry: datetime.fromisoformat(entry["time"]))["id"]


def execute(args):
    action, repo = args.action, args.repo
    if action == "status":
        return status()
    if action == "skill":
        path = HOME / ".agents/skills/dotkeep/SKILL.md"
        guide = """---
name: dotkeep
description: Inspect and restore Omarchy desktop snapshots with Dotkeep.
---
Use `dotkeep status --json` and `dotkeep history --json` to inspect local backups.
Add `--repo OWNER/NAME` to access a private GitHub backup.
Show the user the output of `dotkeep preview --json` before an apply.
Only apply a requested snapshot with `dotkeep apply --snapshot ID --yes`.
Use `dotkeep apps --json` to review packages. Installation is interactive.
Keep recovery keys off the command line and out of chat.
"""
        if path.exists() and path.read_text() != guide:
            raise ValueError(f"Existing skill at {path} differs. Preserving it.")
        write(path, guide.encode())
        return {"message": str(path)}
    if action == "install":
        if not sys.stdin.isatty():
            raise ValueError("Run install from a terminal.")
        install(json.loads((STATE / "install.json").read_text()))
        return {"message": "Package review complete."}
    vault = STATE / "local"
    if repo:
        repo, vault, url, branch = github(repo, args.create and action == "backup")
    exists = (vault / "store/config").is_file()
    if not exists and action != "backup":
        raise ValueError("No snapshot found. Check the repository or make a backup first.")
    key = ""
    if args.key_stdin:
        key = sys.stdin.readline().strip()
    elif not KEY.exists() and exists and sys.stdin.isatty():
        key = getpass.getpass("Recovery key: ").strip()
    previous = KEY.exists()
    unlock(key, not exists)
    if exists and not previous:
        try:
            restic(vault, "cat", "config")
        except Exception:
            KEY.unlink(missing_ok=True)
            raise
    if action == "backup":
        profile = snapshot(vault)
        sent = 0
        if repo:
            sent = publish(vault, repo, url, branch)
            write(STATE / "repo", repo.encode())
        summary = describe(profile)
        write(STATE / ("last-remote" if repo else "last-local"), summary.encode())
        return {
            "sent": sent,
            "message": ("Pushed to " + repo if repo else "Saved locally")
            + "\n"
            + summary
            + "\nStore your recovery key off this laptop. "
            + str(KEY),
            "skipped": profile["skipped"],
        }
    if action == "history":
        return {"snapshots": json.loads(restic(vault, "snapshots", "--json"))}
    if action == "verify":
        restic(vault, "check", "--read-data")
        return {"message": "Verified all encrypted data."}
    if args.snapshot == "latest":
        args.snapshot = latest_id(vault)
    profile = saved(vault, args.snapshot)
    if repo:
        write(STATE / "repo", repo.encode())
    if action == "apps":
        plan = app_plan(profile, args.full)
        write(STATE / "install.json", json.dumps(plan).encode())
        return {"message": describe(profile), "plan": plan, "apps": profile["apps"]}
    target = args.target.absolute() if args.target else HOME
    if args.target and (
        target.resolve() == HOME.resolve() or target.is_symlink() or target.exists() and any(target.iterdir())
    ):
        raise ValueError("Choose an empty test directory.")
    if action == "apply" and not args.yes:
        raise ValueError("Preview first, then pass --yes to apply.")
    if action == "apply" and target == HOME and not shutil.which("omarchy"):
        raise ValueError("Apply needs Omarchy. Use --target with an empty directory for a test restore.")
    result = restore(vault, args.snapshot, target, args.hardware, action == "apply")
    result["id"] = args.snapshot
    result["message"] = (
        f"{result['snapshot']}\n{result['changed']} files to update · {len(result['skipped'])} skipped"
        if action == "preview"
        else f"Applied {result['changed']} files. Originals in {result['originals']}. "
        "Sign out and back in to reload your session."
    )
    return result


def main():
    global STREAM_PROGRESS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="Dotkeep 0.1.0")
    parser.add_argument(
        "action",
        choices=["status", "backup", "verify", "history", "preview", "apply", "apps", "install", "skill"],
    )
    parser.add_argument("subcommand", choices=["install"], nargs="?")
    parser.add_argument("--repo", default="", help="private GitHub URL or owner/name, otherwise local")
    parser.add_argument("--snapshot", default="latest")
    parser.add_argument(
        "--progress", action="store_true", help="Stream JSON progress events before the result"
    )
    parser.add_argument("--target", type=Path, help="empty test directory, no desktop activation")
    for flag in ("json", "create", "key-stdin", "full", "hardware", "yes"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_args()
    STREAM_PROGRESS = args.progress
    if (args.action == "skill") != (args.subcommand == "install"):
        parser.error("Use skill install to install the local guide.")
    os.umask(0o077)
    try:
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (STATE / "lock").open("a") as lock:
            if args.action != "status":
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = execute(args)
        print(json.dumps(result, indent=None if args.json or args.progress else 2))
    except BlockingIOError:
        print("Another Dotkeep operation is running. Try again when it finishes.", file=sys.stderr)
        return 1
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
