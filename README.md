# Neovim Harness

**Edit Markdown in Neovim. Paste rich text.**

Copy formatted text from your browser. Run `neovim.harness -m` to edit it as Markdown in Neovide. Save, quit and paste it into an email with the links, lists and bold text intact.

Neovim Harness uses the Wayland clipboard and keeps your drafts on disk. Come back tomorrow with `neovim.harness -r`.

[Install on Arch Linux](#install-on-arch-linux) · [Try it on this README](#try-it-on-this-readme) · [Use it inside Neovim](#use-it-inside-neovim) · [Resume a draft](#resume-a-draft)

![A rider in a windswept ushanka flies a Neovim jet engine through the clouds.](docs/images/harness-comic.webp)

## Try it on this README

![A draft opens in Neovide as Markdown. One substitution changes both occurrences of Friday to Monday. Pasting the result preserves the list, link and bold text.](docs/images/clipboard-demo.webp)

[Watch the 15-second screencast as an MP4](docs/images/clipboard-demo.mp4) · Recorded in Neovide and a local email draft form in Chromium.

The team demo just moved to Monday. Update the invitation below with one Vim command.

---

Hi team, we’re showing off Neovim Harness on **Friday afternoon**.

- Pick a feature from the [project README](https://github.com/coordinatio/neovim.harness#readme).
- Send me your example by **Friday morning**.

---

1. After [installation](#install-on-arch-linux), copy the invitation between the two lines in your browser.
2. Type `neovim.harness -m` in a terminal. Copying the command would replace the invitation on your clipboard.
3. In Neovide, run `:%s/Friday/Monday/g` and then `:wq`.
4. Paste into a rich-text email. Both dates should now say **Monday**, with the bold text, bullet points and clickable link intact.

Pandoc converts clipboard HTML to Markdown and builds fresh HTML using the [bundled stylesheet](src/neovim_harness/data/github-pandoc.css). The destination app decides which styles to keep.

> [!NOTE]
> Clipboard drafts stay on disk under `~/.neovim.harness/sessions/` until you remove them. Quitting without saving still puts the last saved version on the clipboard.

## Install on Arch Linux

Run these commands in a Wayland terminal with the Arch build tools installed. Make sure `python-premailer` and `python-cssutils` are available to the build first.

```sh
git clone https://github.com/coordinatio/neovim.harness.git
cd neovim.harness/packaging/arch
makepkg -si
neovim.harness --check-environment
```

The package includes the CLI, six desktop launchers and the optional Neovim module. On KDE Plasma, open **System Settings → Shortcuts** and bind **Neovim Harness: Edit Formatted Text** to a key. Now you can copy text, press your shortcut, edit and paste.

**Check your Neovim config.** New documents, named sessions and resumed sessions run `:start`. Both formatted modes run `:colorscheme retrobox`. Harness expects these commands to work in your setup. The environment check skips them.

<details>
<summary>Dependencies and running from a checkout</summary>

The [Arch package](packaging/arch/PKGBUILD) uses Python 3.11+, `python-lxml`, `python-premailer`, `python-cssutils`, `pandoc-cli`, `wl-clipboard`, `neovide`, `neovim`, `git` and `kdialog`. The build runs the tests and checks your Wayland environment.

From the repository root, install the CLI in a Python virtual environment with `python -m pip install -e .`. Install the external programs separately. Run `neovim.harness --check-environment` for a full report.

Terminal sessions work without Wayland. They check for `nvim`, Git and the bundled editor scripts.

</details>

## Choose a command

Search for **Neovim Harness** in KRunner or use the commands below.

| Launcher | Command | What opens | Clipboard on exit |
| --- | --- | --- | --- |
| Edit Formatted Text | `neovim.harness -m` | Clipboard HTML as Markdown | Styled HTML |
| New Formatted Text | `neovim.harness -n` | Blank Markdown document | Styled HTML |
| Edit Plain Text | `neovim.harness -p` | Clipboard text | Plain text |
| New Plain Text | `neovim.harness` | Blank document | Plain text |
| New Session | `neovim.harness -s` | Empty Git repository | Unchanged |
| Resume Session | `neovim.harness -r` | Session picker | Unchanged |

Choose one mode per invocation. Add `-v` or `--verbose` for debug logs.

**Getting an empty document with `-m`?** The source app needs to put `text/html` on the clipboard. For plain text, copy the source again and use `-p`. Formatted modes write only `text/html`, so paste into an app that accepts HTML. Plain modes write only `text/plain`.

## Resume a draft

Run `neovim.harness -r` to find yesterday’s clipboard draft or a named session. The picker shows recent activity first and previews up to three text files. Type to filter, press Enter to open or Esc to cancel. **Resuming leaves your current clipboard alone.**

If a quick edit grows into a project, run `:HarnessRename` inside the editor and give it a title. Harness saves your files, renames the directory, initializes Git if needed and reopens the session in the same editor. A successful rename stops clipboard updates for both the original and reopened session.

To start a project from scratch, use `neovim.harness -s` and enter a title. You get an empty Git repository on `main`. The editor starts in that directory.

<details>
<summary>Editor choice, session files and rename behavior</summary>

`-s` (`--session`) and `-r` (`--resume`) use terminal Neovim when both stdin and stdout are terminals. Otherwise they use Neovide. Use `--gui` to force Neovide or `--console` to require a terminal on both streams. Ctrl-C or EOF cancels the terminal title prompt.

Set `NEOVIM_HARNESS_SESSIONS` to an absolute path to change the session root. Relative paths are ignored. The default layout looks like this.

```text
~/.neovim.harness/sessions/
├── doc-260310140000/
│   └── doc-260310140000.md
└── doc-260310150000--Release-notes/
```

Clipboard files have permissions `0600`. Titles keep letters and digits, including Cyrillic. Spaces become hyphens. Titles are limited to 80 characters and 200 UTF-8 bytes. Name collisions add `-2`, `-3` and so on.

The picker sorts sessions by the most recently modified regular file and previews the first 10 lines of up to three recent text files. Searching for `release notes` matches `release-notes`. Repeated hyphens count as one. Spaces and hyphens alone show all sessions.

Save modified unnamed buffers before running `:HarnessRename`. If the rename request cannot be written or the editor cannot quit, the editor stays open. The rename keeps the timestamp and updates the matching clipboard filename. A failed Git initialization can remove a newly created named directory if it is empty or contains only `.git`.

The session folder is the working directory, so a separately installed plugin such as `yapt.nvim` can keep its state alongside your files.

</details>

## Use it inside Neovim

Already writing in Neovim? With the Arch package and Neovim 0.10 or newer, add this to your config.

```lua
require("neovim_harness").setup()
```

| Action | Mapping | Command |
| --- | --- | --- |
| Copy selected Markdown as styled HTML | Visual `<leader>mh` | `:HarnessCopyHtml` |
| Insert clipboard HTML as Markdown or replace a selection | Normal or Visual `<leader>mp` | `:HarnessPasteMarkdown` |

The module runs conversions in the background without opening Neovide. Your usual `p` binding stays intact. Undo a paste with a single `u`.

<details>
<summary>Custom mappings and module lookup errors</summary>

```lua
require("neovim_harness").setup({
  command = "neovim.harness",
  mappings = {
    copy_html = "<leader>mh",
    paste_markdown = "<leader>mp",
  },
})
```

Set either mapping to `false` to keep just the command for that action. Calling `setup()` again replaces previous mappings and commands.

If `lazy.nvim` or another configuration resets your runtime path and you see `module 'neovim_harness' not found`, add the installed module directory before calling `setup()`.

```lua
vim.opt.runtimepath:append("/usr/share/nvim/site/pack/neovim-harness/start/neovim-harness")
require("neovim_harness").setup()
```

For a source checkout, use `<checkout>/share/nvim/site/pack/neovim-harness/start/neovim-harness` instead. The CLI must also be on Neovim’s PATH or configured with the `command` option.

</details>

<details>
<summary>Selections, ranges and background jobs</summary>

Characterwise and linewise selections work in Visual and Select mode. Blockwise selections are unsupported. The module handles combining characters, emoji, exclusive selection and virtual columns. A replacement includes any line break covered by the highlight.

Copy leaves the buffer alone. A blank selection leaves the clipboard unchanged. `:2HarnessCopyHtml` copies all of line 2. A two-address range uses the last visual selection when its line numbers match and otherwise uses whole lines.

Normal-mode paste inserts after the cursor and positions it like `p`. Visual paste replaces the selection. An empty result leaves the selection intact.

A new request cancels a pending conversion. If the buffer changes during a paste, the result is discarded. Missing clipboard HTML, a missing helper or a conversion failure produces an error and leaves the buffer unchanged.

</details>

## Use it in a shell

The same two helpers work in pipelines without opening an editor or creating session files.

```sh
# Save formatted clipboard content as Markdown
neovim.harness --clipboard-to-markdown > draft.md

# Copy a UTF-8 Markdown file as styled HTML
neovim.harness --markdown-to-clipboard < draft.md
```

The first command reads `text/html` and writes Markdown to stdout. The second writes `text/html` to the clipboard and keeps stdout empty. Both send diagnostics to stderr and exit with status 1 on conversion or clipboard errors.

## License

[MIT](LICENSE)
