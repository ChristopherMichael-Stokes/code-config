# code-config

VS Code user config, symlinked into the VS Code user directory on Linux, macOS and Windows.

```sh
make setup     # install the prek git hook
make install   # link config/ entries, install listed extensions
make status    # show link and extension state, diff any link replaced by a regular file
make export-extensions  # rewrite config/extensions.txt from the installed extensions
make check     # all pre-commit checks via uvx prek
make update-hooks  # bump hook revs older than 7 days
```

- Windows without make: `uv run sync.py <install|status|export-extensions>`.
- Managed entries: `settings.json`, `keybindings.json`, `snippets/`.
- Extensions: ids in `config/extensions.txt`, installed with `code --install-extension`. `install`
  only adds extensions; one removed from the list stays installed until uninstalled by hand.
- User directory: `~/.config/Code/User` on Linux (`$XDG_CONFIG_HOME/Code/User` when set),
  `~/Library/Application Support/Code/User` on macOS, `%APPDATA%\Code\User` on Windows.
- Machine copies that conflict with the repo are kept under `~/.code-config-backup/<timestamp>/`.
- Windows needs Developer Mode (or an elevated shell) to create symlinks.
- VS Code edits `settings.json` and `keybindings.json` through the link when settings change in the
  UI; those edits show up as repo diffs.
- Turn VS Code Settings Sync off: it merges its cloud copy into the linked files and reinstalls
  extensions removed from the list.
- Not synced: `globalStorage/`, `workspaceStorage/`, `History/`, and anything VS Code
  Settings Sync manages.
