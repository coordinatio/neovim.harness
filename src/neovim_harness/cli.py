"""Parse arguments and wire the clipboard, conversion, and editor backends."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from neovim_harness.app import App
from neovim_harness.environment import (
    SUCCESS_TEXT,
    collect_conversion_failures,
    collect_failures,
    collect_html_to_markdown_failures,
    collect_terminal_failures,
    format_report,
)
from neovim_harness.modes import (
    ClipboardToMarkdown,
    EditFormattedText,
    EditPlainText,
    MarkdownToClipboard,
    NamedSession,
    NewFormattedText,
    NewPlainText,
    ResumeSession,
)
from neovim_harness.workspace import OpensWorkspace

logger = logging.getLogger(__name__)

_CONVERSION_MODES = frozenset({"clipboard-to-markdown", "markdown-to-clipboard"})
_SESSION_MODES = frozenset({"new-session", "resume-session"})
_PROCESS_GROUP_ENV = "NEOVIM_HARNESS_PROCESS_GROUP"

_MODES = {
    "new-plain": NewPlainText,
    "edit-plain": EditPlainText,
    "edit-formatted": EditFormattedText,
    "new-formatted": NewFormattedText,
    "new-session": NamedSession,
    "resume-session": ResumeSession,
}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Edit clipboard text in Neovide and copy the result back, "
            "start or resume a session, or convert between Markdown and clipboard HTML. "
            "By default, session commands use terminal Neovim when both stdin and "
            "stdout are terminals and use Neovide otherwise."
        ),
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose logging",
    )
    parser.add_argument(
        "--check-environment",
        action="store_true",
        help="Check required programs and Python packages, then exit",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "-p",
        dest="mode",
        action="store_const",
        const="edit-plain",
        help="Edit plain text from the clipboard",
    )
    group.add_argument(
        "-m",
        dest="mode",
        action="store_const",
        const="edit-formatted",
        help="Edit formatted HTML from the clipboard as Markdown",
    )
    group.add_argument(
        "-n",
        dest="mode",
        action="store_const",
        const="new-formatted",
        help="Edit a new formatted document",
    )
    group.add_argument(
        "-s",
        "--session",
        dest="mode",
        action="store_const",
        const="new-session",
        help="Start a named session without using the clipboard",
    )
    group.add_argument(
        "-r",
        "--resume",
        dest="mode",
        action="store_const",
        const="resume-session",
        help="Resume a previous session",
    )
    group.add_argument(
        "--clipboard-to-markdown",
        dest="mode",
        action="store_const",
        const="clipboard-to-markdown",
        help="Read text/html from the clipboard and write Markdown to stdout",
    )
    group.add_argument(
        "--markdown-to-clipboard",
        dest="mode",
        action="store_const",
        const="markdown-to-clipboard",
        help="Read Markdown from stdin and copy text/html to the clipboard",
    )
    backend = parser.add_mutually_exclusive_group()
    backend.add_argument(
        "--console",
        dest="backend",
        action="store_const",
        const="console",
        help="Use terminal Neovim for a named or resumed session",
    )
    backend.add_argument(
        "--gui",
        dest="backend",
        action="store_const",
        const="gui",
        help="Use Neovide for a named or resumed session",
    )
    parser.set_defaults(mode="new-plain")
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.backend is not None and args.mode not in _SESSION_MODES:
        parser.error("--console and --gui require --session or --resume")
    return args


def configure_logging(verbose: bool) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.getLogger("neovim_harness").setLevel(
        logging.DEBUG if verbose else logging.INFO
    )


def _fail(message: str) -> NoReturn:
    sys.stderr.write(message.strip("\n") + "\n")
    raise SystemExit(1)


def _read_markdown() -> str:
    try:
        return sys.stdin.buffer.read().decode("utf-8")
    except UnicodeDecodeError:
        _fail("Markdown from stdin is not valid UTF-8.")


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    configure_logging(args.verbose)
    if args.check_environment or args.mode not in _CONVERSION_MODES:
        console = not args.check_environment and _use_console(args)
        failures = collect_terminal_failures() if console else collect_failures()
        if failures:
            sys.stdout.write(format_report(failures))
            raise SystemExit(1)
        if args.check_environment:
            print(SUCCESS_TEXT)
            raise SystemExit(0)
        _run(args.mode, console=console)
        return
    if args.mode == "clipboard-to-markdown":
        failures = collect_html_to_markdown_failures()
    else:
        failures = collect_conversion_failures()
    if failures:
        _fail(format_report(failures))
    _run_conversion(args.mode)


def _use_console(args: argparse.Namespace) -> bool:
    if args.mode not in _SESSION_MODES or args.backend == "gui":
        return False
    has_terminal = sys.stdin.isatty() and sys.stdout.isatty()
    if args.backend == "console" and not has_terminal:
        _fail("--console requires a terminal on both stdin and stdout.")
    return has_terminal


class _SessionWithoutClipboard:
    """Reject unexpected clipboard operations in terminal sessions."""

    def read(self, mimetype: str = "") -> bytes:
        raise AssertionError("Terminal sessions cannot read the clipboard.")

    def write(self, data: str, mimetype: str = "text/plain") -> None:
        raise AssertionError("Terminal sessions cannot write the clipboard.")

    def convert(self, content: bytes | str) -> str:
        raise AssertionError("Terminal sessions cannot convert clipboard content.")


def _run(mode_name: str, *, console: bool) -> None:
    from neovim_harness.assets import AssetPaths, EditorAssets
    from neovim_harness.clipboard import Clipboard, ClipboardError, WaylandClipboard
    from neovim_harness.editor import Editor, NeovideEditor, TerminalEditor
    from neovim_harness.modes import ConvertsHtmlToMarkdown, ConvertsMarkdownToHtml
    from neovim_harness.prompt import (
        KDialogPrompt,
        NamePrompt,
        ShowsError,
        TerminalPrompt,
    )
    from neovim_harness.repository import GitRepository
    from neovim_harness.sessions import SessionStore, sessions_root
    from neovim_harness.workspace import (
        ClipboardSessionSource,
        NamedSessionSource,
        ResumeSessionSource,
        SessionLifecycle,
    )

    sessions = SessionStore(sessions_root(os.environ, Path.home()))
    clipboard: Clipboard
    editor: Editor
    html_to_markdown: ConvertsHtmlToMarkdown
    markdown_to_html: ConvertsMarkdownToHtml
    prompt: NamePrompt
    notifier: ShowsError | None
    if console:
        scripts = EditorAssets.load()
        editor = TerminalEditor(scripts.rename_lua, scripts.resume_lua)
        prompt = TerminalPrompt()
        notifier = None
        unused = _SessionWithoutClipboard()
        clipboard = html_to_markdown = markdown_to_html = unused
    else:
        from neovim_harness.convert import HtmlToMarkdown, MarkdownToHtml

        assets = AssetPaths.load()
        editor = NeovideEditor(assets.rename_lua, assets.resume_lua)
        dialog = KDialogPrompt()
        prompt = notifier = dialog
        clipboard = WaylandClipboard()
        html_to_markdown = HtmlToMarkdown(assets.lua_filter)
        markdown_to_html = MarkdownToHtml(assets.stylesheet)

    git = GitRepository()
    source: OpensWorkspace
    if mode_name == "new-session":
        source = NamedSessionSource(sessions, prompt, git, notifier)
    elif mode_name == "resume-session":
        source = ResumeSessionSource(sessions, editor, notifier)
    else:
        source = ClipboardSessionSource(sessions)
    app = App(
        source=source,
        mode=_MODES[mode_name](),
        clipboard=clipboard,
        editor=editor,
        html_to_markdown=html_to_markdown,
        markdown_to_html=markdown_to_html,
        lifecycle=SessionLifecycle(sessions, git, notifier),
    )
    try:
        app.run()
    except ClipboardError as exc:
        # An editor-mode publish can still time out or lose the clipboard.
        _fail(str(exc))


def _lead_helper_process_group() -> None:
    """Lead a process group only when the Neovim plugin launched this helper.

    vim.system kill signals one pid. Pandoc and wl-paste/wl-copy are children
    of this process, so they keep running unless the plugin can signal the
    group. In-process callers, including unit tests that call main(), do not
    set NEOVIM_HARNESS_PROCESS_GROUP and must not call setpgrp.
    """
    if os.environ.get(_PROCESS_GROUP_ENV) != "1":
        return
    try:
        os.setpgrp()
    except OSError:
        # Already a group leader, as under setsid. The plugin falls back to
        # signaling the helper's own pid.
        logger.debug("Could not lead a new process group")


def _run_conversion(mode_name: str) -> None:
    _lead_helper_process_group()
    # Converters import optional packages. Load them only after the check passes.
    from neovim_harness.assets import ConversionAssets
    from neovim_harness.clipboard import ClipboardError, WaylandClipboard
    from neovim_harness.convert import ConversionError, HtmlToMarkdown, MarkdownToHtml

    assets = ConversionAssets.load()
    clipboard = WaylandClipboard()
    try:
        if mode_name == "clipboard-to-markdown":
            ClipboardToMarkdown().run(
                clipboard,
                HtmlToMarkdown(assets.lua_filter),
                sys.stdout.buffer,
            )
            return
        MarkdownToClipboard().run(
            _read_markdown(),
            clipboard,
            MarkdownToHtml(assets.stylesheet),
        )
    except (ClipboardError, ConversionError) as exc:
        _fail(str(exc))
