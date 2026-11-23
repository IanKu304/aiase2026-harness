"""Adapter discovery and loading for aiase-harness."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Protocol

from harness.actions import Action, Context


class Adapter(Protocol):
    """Protocol implemented by every agent adapter."""

    NAME: str

    def detect(self, ctx: Context) -> bool:
        ...

    def plan(self, ctx: Context) -> list[Action]:
        ...


ADAPTER_PATHS: dict[str, str] = {
    "claude": "adapters/claude-code/adapter.py",
    "agy": "adapters/antigravity/adapter.py",
    "codex": "adapters/codex/adapter.py",
    "cursor": "adapters/cursor/adapter.py",
    "hermes": "adapters/hermes/adapter.py",
}

KNOWN_AGENTS: tuple[str, ...] = ("claude", "agy", "codex", "cursor", "hermes")


def _load_adapter_module(name: str, path: Path) -> Adapter:
    module_name = f"aiase_adapter_{name}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load adapter '{name}' from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module  # type: ignore[return-value]


def load_adapters(repo_root: Path) -> dict[str, Adapter]:
    """Load all registered S2 adapters."""
    adapters: dict[str, Adapter] = {}
    for name in KNOWN_AGENTS:
        rel_path = ADAPTER_PATHS[name]
        adapters[name] = _load_adapter_module(name, repo_root / rel_path)
    return adapters
