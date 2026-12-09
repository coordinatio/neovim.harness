"""Resolve package-data paths that Pandoc and the editors can open."""

from __future__ import annotations

from importlib.resources import as_file, files
from pathlib import Path


class ConversionAssets:
    """The Pandoc filter and stylesheet. Resource files stay open while this lives."""

    def __init__(
        self,
        lua_filter: Path,
        stylesheet: Path,
        _open_resources: list[object],
    ) -> None:
        self.lua_filter = lua_filter
        self.stylesheet = stylesheet
        self._open_resources = _open_resources

    @classmethod
    def load(cls) -> ConversionAssets:
        open_resources: list[object] = []
        return cls(
            _as_path("backics.lua", open_resources),
            _as_path("github-pandoc.css", open_resources),
            open_resources,
        )


class EditorAssets:
    """The session scripts. Resource files stay open while this lives."""

    def __init__(
        self,
        rename_lua: Path,
        resume_lua: Path,
        _open_resources: list[object],
    ) -> None:
        self.rename_lua = rename_lua
        self.resume_lua = resume_lua
        self._open_resources = _open_resources

    @classmethod
    def load(cls) -> EditorAssets:
        open_resources: list[object] = []
        return cls(
            _as_path("rename.lua", open_resources),
            _as_path("resume.lua", open_resources),
            open_resources,
        )


class AssetPaths:
    def __init__(
        self,
        lua_filter: Path,
        stylesheet: Path,
        rename_lua: Path,
        resume_lua: Path,
        _open_resources: list[object],
    ) -> None:
        self.lua_filter = lua_filter
        self.stylesheet = stylesheet
        self.rename_lua = rename_lua
        self.resume_lua = resume_lua
        self._open_resources = _open_resources

    @classmethod
    def load(cls) -> AssetPaths:
        conversion = ConversionAssets.load()
        editor = EditorAssets.load()
        return cls(
            conversion.lua_filter,
            conversion.stylesheet,
            editor.rename_lua,
            editor.resume_lua,
            conversion._open_resources + editor._open_resources,
        )


def _as_path(name: str, open_resources: list[object]) -> Path:
    resource = files("neovim_harness").joinpath("data").joinpath(name)
    context = as_file(resource)
    path = Path(context.__enter__())
    open_resources.append(context)
    return path
