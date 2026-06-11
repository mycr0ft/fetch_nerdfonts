#!/usr/bin/env python3
"""Nerd Fonts TUI - Interactive downloader for Nerd Fonts."""

import io
import subprocess
import zipfile
from pathlib import Path

import httpx
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.message import Message
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Label, ProgressBar, Static

FONTS_DIR = Path.home() / ".local" / "share" / "fonts"
API_URL = "https://api.github.com/repos/ryanoasis/nerd-fonts/releases/latest"


def get_installed_fonts() -> set[str]:
    if not FONTS_DIR.is_dir():
        return set()
    return {d.name for d in FONTS_DIR.iterdir() if d.is_dir()}


async def fetch_fonts() -> tuple[str, list[str], set[str]]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(API_URL, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        tag = data["tag_name"]
        names = sorted({
            asset["name"][:-4]
            for asset in data["assets"]
            if asset["name"].endswith(".zip")
        })
        installed = get_installed_fonts()
        return tag, names, installed


class FontToggle(Static):
    class Changed(Message):
        def __init__(self, font_name: str, toggled: bool) -> None:
            super().__init__()
            self.font_name = font_name
            self.toggled = toggled

    def __init__(self, font_name: str, installed: bool = False, toggled: bool = False):
        super().__init__()
        self.font_name = font_name
        self.installed = installed
        if installed:
            self.toggled = True
        else:
            self.toggled = toggled
        self._render_text()

    def _render_text(self):
        if self.installed:
            self.update(f" [\u2713]  {self.font_name}")
        else:
            mark = "\u2713" if self.toggled else " "
            self.update(f" [{mark}]  {self.font_name}")
        self.set_class(self.installed, "installed")

    def on_click(self):
        if not self.installed:
            self._toggle()

    def _toggle(self):
        self.toggled = not self.toggled
        self._render_text()
        self.post_message(self.Changed(self.font_name, self.toggled))


class LoadingScreen(Screen):
    def compose(self):
        yield Static("Fetching available Nerd Fonts\nand checking installed fonts...", id="loading-text")

    def on_mount(self):
        self._fetch()

    @work(exclusive=True)
    async def _fetch(self):
        try:
            tag, fonts, installed = await fetch_fonts()
            self.app.push_screen(MainScreen(tag, fonts, installed))
        except httpx.HTTPStatusError as e:
            msg = f"HTTP {e.response.status_code}"
            if e.response.status_code == 403:
                msg += " - GitHub API rate limit exceeded. Try again later."
            self.query_one("#loading-text", Static).update(f"Error: {msg}")
        except Exception as e:
            self.query_one("#loading-text", Static).update(f"Error: {e}")


class MainScreen(Screen):
    BINDINGS = [
        ("ctrl+a", "select_all", "Select All"),
        ("ctrl+d", "deselect_all", "Deselect All"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self, tag: str, fonts: list[str], installed: set[str]):
        super().__init__()
        self.tag = tag
        self.fonts = fonts
        self.installed = installed
        self.font_toggles: dict[str, FontToggle] = {}

    def compose(self):
        with Vertical():
            yield Header()
            yield Input(placeholder="Type to filter fonts...", id="search")
            with Horizontal(id="actions"):
                yield Button("Select All", id="select-all")
                yield Button("Deselect All", id="deselect-all")
                yield Button("Download Selected", id="download", variant="primary")
                yield Label(id="count")
            yield ScrollableContainer(id="font-list")
            yield Button("Quit", id="quit", variant="error")
            yield Footer()

    def on_mount(self):
        self.query_one("#search", Input).focus()
        self._update_count()
        container = self.query_one("#font-list", ScrollableContainer)
        for name in self.fonts:
            toggle = FontToggle(name, installed=name in self.installed)
            self.font_toggles[name] = toggle
            container.mount(toggle)

    def _update_count(self):
        total = len(self.fonts)
        installed_count = sum(1 for n in self.fonts if n in self.installed)
        selected = sum(1 for t in self.font_toggles.values() if t.toggled and not t.installed)
        self.query_one("#count", Label).update(f"{selected} to download ({installed_count} installed)")

    def action_select_all(self):
        for t in self.font_toggles.values():
            if not t.installed:
                t.toggled = True
                t._render_text()
        self._update_count()

    def action_deselect_all(self):
        for t in self.font_toggles.values():
            if not t.installed:
                t.toggled = False
                t._render_text()
        self._update_count()

    def action_download(self):
        selected = [n for n, t in self.font_toggles.items() if t.toggled and not t.installed]
        if selected:
            self.app.push_screen(DownloadScreen(self.tag, selected))

    def _set_all(self, state: bool):
        for t in self.font_toggles.values():
            if not t.installed:
                t.toggled = state
                t._render_text()
        self._update_count()

    def on_font_toggle_changed(self, event: FontToggle.Changed):
        self._update_count()

    def action_quit(self):
        self.app.exit()

    def on_button_pressed(self, event: Button.Pressed):
        match event.button.id:
            case "select-all":
                self.action_select_all()
            case "deselect-all":
                self.action_deselect_all()
            case "download":
                self.action_download()
            case "quit":
                self.action_quit()

    def on_input_changed(self, event: Input.Changed):
        query = event.value.lower()
        for name, toggle in self.font_toggles.items():
            toggle.display = query in name.lower()


class DownloadScreen(Screen):
    BINDINGS = [
        ("escape", "go_back", "Back"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self, tag: str, fonts: list[str]):
        super().__init__()
        self.tag = tag
        self.fonts_to_download = fonts

    def compose(self):
        with Vertical():
            yield Header()
            yield Label(f"Downloading {len(self.fonts_to_download)} font(s)...", id="dl-title")
            yield ProgressBar(total=len(self.fonts_to_download), id="progress")
            yield ScrollableContainer(id="dl-log")
            with Horizontal(id="dl-actions"):
                yield Button("Back", id="dl-back", variant="default")
                yield Button("Quit", id="dl-quit", variant="error")
            yield Footer()

    def on_mount(self):
        self.query_one("#dl-actions").display = False
        self._download_all()

    def action_go_back(self):
        self.app.pop_screen()

    def action_quit(self):
        self.app.exit()

    def on_button_pressed(self, event: Button.Pressed):
        match event.button.id:
            case "dl-back":
                self.action_go_back()
            case "dl-quit":
                self.action_quit()

    @work(exclusive=True)
    async def _download_all(self):
        log = self.query_one("#dl-log", ScrollableContainer)
        bar = self.query_one("#progress", ProgressBar)

        FONTS_DIR.mkdir(parents=True, exist_ok=True)

        async with httpx.AsyncClient() as client:
            for i, font in enumerate(self.fonts_to_download):
                url = f"https://github.com/ryanoasis/nerd-fonts/releases/download/{self.tag}/{font}.zip"
                await log.mount(Static(f"Downloading {font}..."))

                try:
                    resp = await client.get(url, timeout=120, follow_redirects=True)
                    resp.raise_for_status()

                    font_dir = FONTS_DIR / font
                    font_dir.mkdir(exist_ok=True)

                    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                        zf.extractall(font_dir)

                    await log.mount(Static(f"  \u2713 Installed"))
                except Exception as e:
                    await log.mount(Static(f"  \u2717 {e}"))

                bar.progress = i + 1

        await log.mount(Static(""))
        await log.mount(Static("Updating font cache..."))
        try:
            subprocess.run(["fc-cache", "-f", str(FONTS_DIR)], capture_output=True, timeout=60)
            await log.mount(Static("\u2713 Font cache updated"))
        except Exception:
            await log.mount(Static("\u26a0 Could not run fc-cache"))

        await log.mount(Static(""))
        await log.mount(Static("Done! Esc=Back  Ctrl+Q=Quit"))
        self.query_one("#dl-actions").display = True


class NerdFontsApp(App):
    TITLE = "Nerd Fonts Downloader"
    CSS = """
    #actions {
        height: 3;
        margin: 0 1;
    }
    #actions Button {
        margin: 0 1;
    }
    #font-list {
        border: solid $primary;
        height: 1fr;
    }
    FontToggle {
        padding: 0 1;
    }
    FontToggle:hover {
        background: $boost;
    }
    FontToggle.installed {
        color: $text-disabled;
    }
    FontToggle.installed:hover {
        background: transparent;
    }
    #search {
        margin: 1 1 0 1;
    }
    #count {
        padding: 0 2;
        width: 22;
    }
    #dl-log {
        height: 1fr;
        border: solid $primary;
    }
    #dl-title {
        margin: 1;
    }
    #progress {
        margin: 1;
    }
    #loading-text {
        content-align: center middle;
        height: 100%;
    }
    #quit {
        margin: 0 1 0 1;
        width: 10;
    }
    #dl-actions {
        height: 3;
        margin: 0 1;
    }
    #dl-actions Button {
        margin: 0 1;
    }
    """

    def on_mount(self):
        self.push_screen(LoadingScreen())


if __name__ == "__main__":
    NerdFontsApp().run()
