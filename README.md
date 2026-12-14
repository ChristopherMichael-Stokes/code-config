# code-config

VS Code user config. `make install` symlinks each entry in `config/` (`settings.json`,
`keybindings.json`, `snippets/`) into the VS Code user directory and installs the extensions listed
in `config/extensions.txt`, on Linux, macOS and Windows.

## Setup

```sh
make setup     # install the pre-commit hook
make install   # link config/ and install listed extensions
```

- Windows: turn on Developer Mode (needed for symlinks) and run `setx PYTHONUTF8 1` (needed by
  `make check`). Without make: `uv run sync.py install`.
- Turn VS Code Settings Sync off. It merges its cloud copy into the linked files and reinstalls
  extensions removed from the list.
- An entry that exists only on the machine is moved into `config/`. One that exists in both is
  backed up to `~/.code-config-backup/<timestamp>/`, then replaced by the link.

## Commands

```sh
make status             # link and extension state; diffs any link replaced by a regular file
make export-extensions  # rewrite config/extensions.txt from the installed extensions
make check              # all pre-commit checks
make update-hooks       # bump pre-commit hook versions older than 7 days
```

## Gotchas

- `install` only adds extensions. One removed from the list stays installed until uninstalled by
  hand.
- Changing settings in the VS Code UI edits the repo files through the link, so they show up as
  diffs.
- User directory: `~/.config/Code/User` on Linux (`$XDG_CONFIG_HOME/Code/User` when set),
  `~/Library/Application Support/Code/User` on macOS, `%APPDATA%\Code\User` on Windows.
- Not synced: `globalStorage/`, `workspaceStorage/`, `History/`, and anything Settings Sync manages.
