"""Blocking editor launches and the session picker."""

from __future__ import annotations

import logging
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NoReturn, Protocol

from neovim_harness.repository import without_git_location

logger = logging.getLogger(__name__)

# Neovide reads these from the environment and would leave the session directory
# or attach to an existing Neovim. They stay set in this process.
_NEOVIDE_LAUNCH = frozenset({"NEOVIDE_CHDIR", "NEOVIDE_SERVER"})

# Neovide's default title is the full path. The taskbar keeps the start of that
# string, so every session looks the same. Show the session directory and, when
# a file is open, its path inside that directory. titlelen 0 keeps the directory
# name at the front instead of shortening a long title to its end.
_SESSION_TITLE = (
    "set title titlelen=0 "
    "titlestring=%{empty(expand('%:.'))"
    "?fnamemodify(getcwd(),':t')"
    ":fnamemodify(getcwd(),':t').'/'.expand('%:.')}"
)


class Editor(Protocol):
    def open(
        self,
        directory: Path,
        ex_commands: Sequence[str],
        file_path: Path | None,
        rename_request: Path,
    ) -> None: ...

    def pick(self, catalog_path: Path, choice_path: Path) -> int: ...


class _SessionEditor:
    _picker_prefix: tuple[str, ...]
    _missing_executable: str
    _stream: int | None
    _check_open_status = False

    def __init__(self, rename_lua: Path, resume_lua: Path) -> None:
        self._rename_lua = rename_lua
        self._resume_lua = resume_lua

    def open(
        self,
        directory: Path,
        ex_commands: Sequence[str],
        file_path: Path | None,
        rename_request: Path,
    ) -> None:
        options = [*ex_commands, "-c", _SESSION_TITLE, "-c", _lua_dofile(self._rename_lua)]
        target = file_path if file_path is not None else directory
        logger.info("Opening editor: %s", target)
        status = self._run(
            self._open_command(options, file_path),
            directory,
            _child_environ({"NEOVIM_HARNESS_RENAME_FILE": str(rename_request)}),
        )
        if self._check_open_status and status != 0:
            logger.error("Neovim exited with status %d.", status)
            sys.exit(1)

    def pick(self, catalog_path: Path, choice_path: Path) -> int:
        command = [
            *self._picker_prefix,
            "--noplugin",
            "-i",
            "NONE",
            "-u",
            "NONE",
            "-c",
            _lua_dofile(self._resume_lua),
        ]
        logger.info("Opening session list.")
        return self._run(
            command,
            catalog_path.parent,
            _child_environ(
                {
                    "NEOVIM_HARNESS_CATALOG": str(catalog_path),
                    "NEOVIM_HARNESS_CHOICE": str(choice_path),
                }
            ),
        )

    def _open_command(self, options: Sequence[str], file_path: Path | None) -> list[str]:
        raise NotImplementedError

    def _run(self, command: Sequence[str], cwd: Path, environ: Mapping[str, str]) -> int:
        if not cwd.exists():
            _missing_session_directory()
        try:
            completed = subprocess.run(
                command,
                check=False,
                cwd=cwd,
                env=dict(environ),
                stdin=self._stream,
                stdout=self._stream,
                stderr=self._stream,
            )
        except FileNotFoundError:
            if not cwd.exists():
                _missing_session_directory()
            logger.error(self._missing_executable)
            sys.exit(1)
        except Exception as exc:
            logger.error("Failed to launch editor: %s", exc)
            sys.exit(1)
        return completed.returncode


class NeovideEditor(_SessionEditor):
    _picker_prefix = ("neovide", "--no-fork", "--")
    _missing_executable = (
        "Neovide executable not found. Is it installed and in your PATH?"
    )
    _stream = subprocess.DEVNULL

    def _open_command(self, options: Sequence[str], file_path: Path | None) -> list[str]:
        command = ["neovide", "--no-fork"]
        if file_path is not None:
            command.append(str(file_path))
        return [*command, "--", *options]


class TerminalEditor(_SessionEditor):
    _picker_prefix = ("nvim",)
    _missing_executable = "The nvim command is not on PATH."
    _stream = None
    _check_open_status = True

    def _open_command(self, options: Sequence[str], file_path: Path | None) -> list[str]:
        command = ["nvim", *options]
        if file_path is not None:
            command.extend(["--", str(file_path)])
        return command


def _missing_session_directory() -> NoReturn:
    logger.error("The session directory is gone.")
    sys.exit(1)


def _child_environ(updates: Mapping[str, str]) -> dict[str, str]:
    """Editor environment. Launch overrides stay in the parent."""
    environ = without_git_location(updates)
    for key in _NEOVIDE_LAUNCH:
        environ.pop(key, None)
    return environ


def _lua_dofile(path: Path) -> str:
    text = str(path)
    equals = "="
    while f"]{equals}]" in text:
        equals += "="
    return f"lua dofile([{equals}[{text}]{equals}])"
