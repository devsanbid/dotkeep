![Dotkeep showing an example Omarchy desktop](share/preview.png)

# Dotkeep

Back up an Omarchy workstation to a private GitHub repository and rebuild your workflow on another Omarchy installation. The Qt Quick window follows the live palette, text size and window rounding. The screenshot uses example data.

## Start here

From this directory, run `./bin/dotkeep`. It builds the GUI on first use. Run `./bin/install` to add Dotkeep to the Omarchy launcher. Keep the project in place because the launcher points to its build.

On a fresh Omarchy machine, install any missing prerequisites in a terminal.

```sh
omarchy pkg add base-devel cmake qt6-base qt6-declarative qt6-svg qt6-wayland python git github-cli restic
gh auth login --hostname github.com
```

1. Choose **Recovery key**. Save the key in a password manager you can access after losing your laptop. If there is no key yet, the first backup generates it. **Without the key, GitHub alone cannot restore your settings.** Keep a second trusted way to access your GitHub account.
2. Choose **Back up → GitHub**. Paste the GitHub repository URL or enter `YOUR-USERNAME/omarchy-dotfiles`. For a new repository, tick **Create a new private repository** once. Choose **Back up and push**. On later runs use the same name without the checkbox. An existing repository must be empty or already contain a Dotkeep backup.
3. Wait for the successful push message. The GitHub line records the last successful push from this installation. **Local** creates a separate offline backup and never uploads it. Each GitHub backup captures the current desktop, independently of local history.
4. Repeat after changing your setup. Check the remote copy with `./dotkeep.py verify --repo YOUR-USERNAME/omarchy-dotfiles`. For a full rehearsal, use the empty-directory command below on another machine with your saved key.

### Upload progress

The backup dialog shows collection, encryption, verification and upload separately. During a push it shows Git's reported bytes sent and transfer speed. The percentage compares bytes sent with the estimated size of Git objects the remote branch lacks. Compression can change the final size. Dotkeep waits for GitHub to confirm the push before marking it complete.

**Cancel upload** stops the current Git transfer. The encrypted snapshot and local commit stay on disk. Retry with the same repository and leave **Create a new private repository** unchecked. Git may resend data from an interrupted push. For a terminal progress stream, add `--progress` to the backup command. Each line is a JSON event or the final result.

## Recover after losing a laptop

Start with a compatible Omarchy installation, install the prerequisites above and sign into GitHub. The private backup includes Dotkeep's source under `app/`. Download just that directory first.

```sh
gh repo clone YOUR-USERNAME/omarchy-dotfiles dotkeep-recovery -- --filter=blob:none --sparse
cd dotkeep-recovery
git sparse-checkout set app
cd app
./bin/dotkeep
```

1. Choose **Install apps → GitHub**, enter the same repository and paste your recovery key. Review missing tools. The default covers installed workflow packages including Kitty, tmux, Neovim, Zsh, FastFetch, fonts and cursor themes. The checkbox adds all explicitly installed Arch packages and Flatpak apps. Skip drivers and machine-specific packages you no longer need.
2. **Open terminal** lets you exclude names and confirm each source separately. Arch packages use pacman, foreign packages use yay, and Flatpaks use the saved remote and scope. A foreign package might be local or unavailable from the AUR. Review each build. Add missing Flatpak remotes yourself. A login shell change uses a separate chsh prompt.
3. Choose **Apply config → GitHub → Preview**. Review the paths and choose **Apply now**. Leave monitor and GPU overrides off for different hardware. Applying can execute restored shell code and theme hooks, so only use trusted backups. The app pins the previewed snapshot, verifies it before writing and saves replaced originals in `.dotkeep/undo/<timestamp>/`. It merges files and leaves unrelated files alone. A failed refresh can leave restored files in place. Use the saved originals and `changes.json` for manual recovery.
4. Sign out and in again. Open Kitty. If using the original Zsh setup, a new terminal joins the tmux session named `main` and FastFetch picks a random sticker. Use `ZSH_NO_TMUX=1 zsh` to bypass automatic attachment. Open Neovim with internet access to bootstrap Lazy, then run `:Lazy restore` to reconcile plugins with the saved lockfile.

## What travels

- Omarchy user themes and stock overrides, custom backgrounds, actual current wallpaper, shell layout, plugins, hooks, menu, branding, selected preferences, Omacale, Hyprland bindings, GTK, Qt, icons, cursor settings and user fonts. Omarchy supplies its stock themes and built-in plugins. Package-owned links such as Voxtype and Superwhisper need their packages.
- Kitty, foot, Ghostty, Alacritty, tmux, Bash, Fish, Zsh modules and local plugins, Starship, FastFetch Atelier including images, Neovim configuration and lockfile, editor settings and snippets, Git settings, mise and terminal tools. The allowlist is in `dotkeep.py`.
- All explicitly installed pacman package names plus selected workflow dependencies, the native/foreign split, Flatpaks and login shell. Restoring uses available versions. Applications installed from arbitrary scripts, developer runtimes, running tmux processes, login sessions, account credentials, project directories and personal documents are outside this backup.
- Home paths in small text files are adapted. Local theme links into `~/Projects`, `~/dev` or `~/src` are materialized. Git history is excluded. Third-party themes get an empty .git directory on a fresh restore so Omarchy continues its restricted theme staging. Plugin and theme repositories may need reconnecting for upstream updates. Unsupported links appear in the skipped list.

## Storage and privacy

Dotkeep creates a private `.dotkeep/` directory alongside the worker. Set `DOTKEEP_HOME` to a different private directory for an independent key and history. The key is stored locally in `recovery.key` with mode 0600. Never share this directory or force-add it to Git. Temporary copies, originals and app plans may contain plaintext. Restic encrypts and deduplicates snapshots. GitHub receives the Restic repository and the recovery app, with ordinary Git metadata and Restic key metadata visible. Only a private repository on github.com is accepted. The app never force pushes.

SSH keys, browser profiles, shell history, clipboard state, Git internals and common secret filenames are excluded. Shell startup files, Git settings, plugin files and editor settings can still contain embedded secrets. Review them before backing up and protect the key separately. Restore your passwords and SSH keys from their own trusted backup.

Allow several GB of working space for the first upload and a restore. Large media collections take time. Every snapshot is retained. If a push fails, retry with the same repository and **Create** unchecked. Keep one writer at a time. Diverged Git histories require manual review.

## Terminal and shortcuts

An optional local agent guide is available with `dotkeep skill install` after launcher installation.

The worker runs without Qt or a display. Append `--repo OWNER/NAME` for GitHub, or omit it for local storage. Use `--create` only when making a new remote. The first remote recovery prompts for the key. Automation can pipe it through `--key-stdin`.

```sh
./dotkeep.py status --json
./dotkeep.py backup
./dotkeep.py history
./dotkeep.py verify
./dotkeep.py preview
./dotkeep.py apply --target "$(mktemp -d)" --yes
./dotkeep.py apps --full
./dotkeep.py install
```

The test target skips desktop activation. To restore your actual home, preview first, then use `./dotkeep.py apply --snapshot ID --yes` with the ID from history. Pass `--hardware` for monitor and GPU overrides. Run `bin/test` for offscreen Qt tests and temporary-home Restic and Git round trips.

| Key | Action |
| --- | --- |
| Space | Back up |
| A | Apply config |
| I | Install apps |
| K | Recovery key |
| R | Refresh inventory |
| ? | Shortcuts |
| Esc | Close dialog |
| Q | Quit |
