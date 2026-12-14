# Working in code-config

This repo is the source of the user's VS Code configuration. Everything under `config/` is
symlinked into the VS Code user directory on this machine, so an edit here changes the settings of
every running VS Code window as soon as it is saved.

## Edits are live

- A `config/settings.json` or `config/keybindings.json` that fails to parse makes VS Code report an
  error and ignore the broken file. Run `make check` after editing either (it validates JSON).
- Edit files under `config/`, never through the VS Code user directory. Run `make status` to
  inspect links; run `make install` only when the user asks, since it moves machine-only entries
  into the repo.

## Commands

| Task | Command |
|---|---|
| All checks (ruff, ty, typos, markdown, JSON) | `make check` |
| Link state on this machine | `make status` |

`make check` runs prek on tracked files only; stage new files with `git add -N` first so they are
checked.

## Conventions

- `config/*.json` hold strict JSON (no comments, no trailing commas) so `check-json` can validate
  them, although VS Code itself accepts JSONC.
- Code and docs describe the system as it is: no history, no references to sessions or agents.
