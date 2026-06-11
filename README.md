# Nerd Fonts Downloader

A terminal UI (TUI) tool to browse, select, and install [Nerd Fonts](https://www.nerdfonts.com/) — no manual downloading or symlinking needed.

## Features

- **Browse** all available Nerd Fonts from the latest GitHub release
- **Filter** fonts by name as you type
- **Toggle** individual fonts, or use Select All / Deselect All
- **Already-installed** fonts are detected, greyed out, and skipped automatically
- **Download** selected fonts as `.zip` files and extract them to `~/.local/share/fonts/`
- **Font cache** updated via `fc-cache` after installation
- **Quit** anytime with `Ctrl+Q`

## Requirements

- Python 3.10+
- [textual](https://github.com/Textualize/textual) (`pip install textual`)
- [httpx](https://www.python-httpx.org/) (usually included, otherwise `pip install httpx`)

## Installation

```bash
git clone https://github.com/yourusername/fetch_nerdfonts.git
cd fetch_nerdfonts
pip install textual httpx
```

Or install system-wide dependencies:

```bash
pip install --user textual httpx
```

## Usage

```bash
python3 nerdfonts_tui.py
```

Or make it executable and run directly:

```bash
chmod +x nerdfonts_tui.py
./nerdfonts_tui.py
```

### Key Bindings

| Key       | Action          |
|-----------|-----------------|
| `Ctrl+A`  | Select all      |
| `Ctrl+D`  | Deselect all    |
| `Ctrl+Q`  | Quit            |
| `Esc`     | Go back         |

## How It Works

1. On launch, the app fetches the list of available fonts from the [Nerd Fonts GitHub releases API](https://api.github.com/repos/ryanoasis/nerd-fonts/releases/latest) and checks which ones are already installed in `~/.local/share/fonts/`.
2. The main screen shows all fonts with checkboxes. Installed fonts appear dimmed with a checked marker and cannot be toggled.
3. Click a font to toggle it for download, or use the buttons/keybindings.
4. Press **Download Selected** to download each font's `.zip`, extract it to `~/.local/share/fonts/<FontName>/`, and run `fc-cache` to update the system font cache.

## License

GNU General Public License v3.0 — see [LICENSE](LICENSE).
