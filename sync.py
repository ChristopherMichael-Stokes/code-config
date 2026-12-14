#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
r"""Symlink the VS Code user config tracked in this repo into the VS Code user directory.

The user directory is '~/.config/Code/User' on Linux ('$XDG_CONFIG_HOME/Code/User' when
set), '~/Library/Application Support/Code/User' on macOS and '%APPDATA%\Code\User' on
Windows. Each name in 'MANAGED_ENTRIES' lives in 'config/' and is linked into place:

- 'install' links every entry. An entry that exists only on this machine is moved
  into the repo first; a machine copy that conflicts with the repo copy is preserved
  under '~/.code-config-backup/<timestamp>/' before the link replaces it.
- 'status' reports each entry's state, diffs files whose link was replaced by a
  regular file, and exits non-zero when anything needs 'install'.

Extensions are listed by id in 'config/extensions.txt', one per line, and are
installed through the 'code' command-line tool:

- 'install' also installs every listed extension that is missing; it never
  uninstalls one.
- 'status' also reports listed extensions that are missing (these need 'install')
  and installed extensions that are not listed.
- 'export-extensions' rewrites the list from the extensions installed on this machine.

Usage: ./sync.py {install,status,export-extensions}
(Windows: uv run sync.py {install,status,export-extensions})
"""

import argparse
import difflib
import enum
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

REPO_CONFIG_DIR = Path(__file__).resolve().parent / "config"
BACKUP_ROOT = Path.home() / ".code-config-backup"
MANAGED_ENTRIES = ("settings.json", "keybindings.json", "snippets")
VSCODE_APP_DIR_NAME = "Code"
TEMPORARY_LINK_SUFFIX = ".code-config-tmp"
EXTENSIONS_FILE = REPO_CONFIG_DIR / "extensions.txt"
VSCODE_CLI = "code"
VSCODE_CLI_MISSING = f"'{VSCODE_CLI}' is not on PATH; extensions need the VS Code CLI."
WINDOWS_PRIVILEGE_NOT_HELD = 1314
WINDOWS_SYMLINK_HINT = (
    "Creating symlinks on Windows needs Developer Mode "
    "(Settings > System > For developers) or an elevated shell."
)
REPLACED_HINT = (
    "\nRun install to link. Copy any machine-side changes shown above into config/ "
    "first to keep them."
)


class State(enum.Enum):
    """Relationship between a managed entry's repo copy and its machine path."""

    LINKED = "linked"
    ABSENT = "absent from repo and machine"
    NOT_INSTALLED = "in repo, not linked on this machine"
    MACHINE_ONLY = "on this machine only; install moves it into the repo"
    REPLACED = "regular file or directory where the link should be"
    OTHER_LINK = "symlink that does not point at the repo copy"


NEEDS_INSTALL = {State.NOT_INSTALLED, State.MACHINE_ONLY, State.REPLACED, State.OTHER_LINK}


@dataclass(frozen=True)
class Entry:
    """One managed name, located in the repo and in the VS Code user directory."""

    name: str
    repo_path: Path
    machine_path: Path


def vscode_user_dir() -> Path:
    """Return the directory VS Code reads user settings, keybindings and snippets from."""
    if sys.platform == "win32":
        app_data = Path(os.environ["APPDATA"])
    elif sys.platform == "darwin":
        app_data = Path.home() / "Library" / "Application Support"
    else:
        xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
        app_data = Path(xdg_config_home) if xdg_config_home else Path.home() / ".config"
    return app_data / VSCODE_APP_DIR_NAME / "User"


def managed_entries() -> list[Entry]:
    """Return every entry in 'MANAGED_ENTRIES', located for this machine."""
    machine_dir = vscode_user_dir()
    return [Entry(name, REPO_CONFIG_DIR / name, machine_dir / name) for name in MANAGED_ENTRIES]


def classify(entry: Entry) -> State:
    """Return the current state of 'entry' on this machine."""
    if entry.machine_path.is_symlink():
        points_at_repo = (
            entry.repo_path.exists() and entry.machine_path.resolve() == entry.repo_path.resolve()
        )
        return State.LINKED if points_at_repo else State.OTHER_LINK
    if not entry.machine_path.exists():
        return State.NOT_INSTALLED if entry.repo_path.exists() else State.ABSENT
    return State.REPLACED if entry.repo_path.exists() else State.MACHINE_ONLY


def preserve(source: Path, destination: Path) -> None:
    """Keep 'source''s content at 'destination', leaving files in place.

    A file stays put so the link can later replace it atomically; a directory can't
    be replaced atomically, so it is moved.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir() and not source.is_symlink():
        shutil.move(str(source), str(destination))
    else:
        shutil.copy2(source, destination, follow_symlinks=False)


def link_into_place(entry: Entry) -> None:
    """Replace 'entry''s machine path with a symlink to its repo copy."""
    # link-then-rename so a running VS Code never observes a missing settings file
    temporary_link = entry.machine_path.with_name(entry.machine_path.name + TEMPORARY_LINK_SUFFIX)
    try:
        temporary_link.symlink_to(entry.repo_path, target_is_directory=entry.repo_path.is_dir())
    except OSError as error:
        if getattr(error, "winerror", None) == WINDOWS_PRIVILEGE_NOT_HELD:
            raise SystemExit(WINDOWS_SYMLINK_HINT) from error
        raise
    temporary_link.replace(entry.machine_path)


def install(entries: list[Entry]) -> None:
    """Link every entry that needs it, adopting or backing up what is in the way."""
    backup_dir = BACKUP_ROOT / datetime.now(UTC).astimezone().strftime("%Y%m%d-%H%M%S")
    vscode_user_dir().mkdir(parents=True, exist_ok=True)
    for entry in entries:
        state = classify(entry)
        if state not in NEEDS_INSTALL:
            continue
        if state is State.MACHINE_ONLY:
            preserve(entry.machine_path, entry.repo_path)
            print(f"adopted  {entry.name} into {entry.repo_path}")
        elif state in (State.REPLACED, State.OTHER_LINK):
            preserve(entry.machine_path, backup_dir / entry.name)
            print(f"backed up {entry.name} to {backup_dir / entry.name}")
        link_into_place(entry)
        print(f"linked   {entry.machine_path} -> {entry.repo_path}")


def file_diff(repo_path: Path, machine_path: Path) -> str:
    """Return a unified diff from the repo copy to the machine copy."""
    repo_lines = repo_path.read_text(encoding="utf-8").splitlines(keepends=True)
    machine_lines = machine_path.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = difflib.unified_diff(repo_lines, machine_lines, str(repo_path), str(machine_path))
    return "".join(diff)


def status(entries: list[Entry]) -> int:
    """Print each entry's state; return 1 if any entry needs 'install', else 0."""
    needs_install = False
    for entry in entries:
        state = classify(entry)
        needs_install |= state in NEEDS_INSTALL
        print(f"{entry.name:<18} {state.value}")
        if state is State.REPLACED and entry.machine_path.is_file() and entry.repo_path.is_file():
            print(file_diff(entry.repo_path, entry.machine_path) or "  (contents identical)")
    if needs_install:
        print(REPLACED_HINT)
    return 1 if needs_install else 0


def vscode_cli() -> str:
    """Return the path of the 'code' command-line tool."""
    # resolves code.cmd on Windows, which subprocess cannot find by bare name
    cli = shutil.which(VSCODE_CLI)
    if cli is None:
        raise SystemExit(VSCODE_CLI_MISSING)
    return cli


def installed_extensions() -> set[str]:
    """Return the ids of the extensions installed on this machine, lowercased."""
    listing = subprocess.run(
        [vscode_cli(), "--list-extensions"], check=True, capture_output=True, text=True
    )
    return {line.strip().lower() for line in listing.stdout.splitlines() if line.strip()}


def listed_extensions() -> set[str]:
    """Return the extension ids in 'EXTENSIONS_FILE', lowercased."""
    if not EXTENSIONS_FILE.exists():
        return set()
    lines = EXTENSIONS_FILE.read_text(encoding="utf-8").splitlines()
    return {line.strip().lower() for line in lines if line.strip()}


def install_extensions() -> None:
    """Install every listed extension that is missing from this machine."""
    for extension in sorted(listed_extensions() - installed_extensions()):
        subprocess.run([vscode_cli(), "--install-extension", extension], check=True)
        print(f"installed extension {extension}")


def extensions_status() -> int:
    """Print missing and unlisted extensions; return 1 if any listed one is missing, else 0."""
    listed = listed_extensions()
    installed = installed_extensions()
    missing = sorted(listed - installed)
    for extension in missing:
        print(f"extension {extension:<40} listed, not installed")
    for extension in sorted(installed - listed):
        print(f"extension {extension:<40} installed, not listed")
    return 1 if missing else 0


def export_extensions() -> None:
    """Write the extensions installed on this machine to 'EXTENSIONS_FILE'."""
    ids = sorted(installed_extensions())
    EXTENSIONS_FILE.write_text("".join(f"{extension}\n" for extension in ids), encoding="utf-8")
    print(f"wrote {len(ids)} extensions to {EXTENSIONS_FILE}")


def main() -> int:
    """Parse the command line and run the chosen command."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("install", "status", "export-extensions"))
    arguments = parser.parse_args()
    entries = managed_entries()
    if arguments.command == "export-extensions":
        export_extensions()
        return 0
    if arguments.command == "install":
        install(entries)
        install_extensions()
        return 0
    return max(status(entries), extensions_status())


if __name__ == "__main__":
    sys.exit(main())
