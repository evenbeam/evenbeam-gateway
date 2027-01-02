"""Which models of an Ollama run on another computer."""

from __future__ import annotations

import time
from typing import Any


class CloudModels:
    """Ollama serves its cloud models at the address of the local ones and
    sends their text to ollama.com. The name tells most of them
    (``gpt-oss:120b-cloud``). A copy can have any name; the server marks it
    in its list of models."""

    HOST = "ollama.com"
    MARKS = ("remote_host", "remote_model")
    KEEP_S = 30.0

    def __init__(self) -> None:
        self._remote: dict[str, bool] = {}
        self._read_at = float("-inf")

    @staticmethod
    def by_name(model: str) -> bool:
        tag = model.lower().rpartition(":")[2]
        return tag == "cloud" or tag.endswith("-cloud")

    @classmethod
    def is_marked(cls, entry: dict[str, Any]) -> bool:
        return cls.by_name(str(entry.get("name", ""))) or any(
            entry.get(mark) for mark in cls.MARKS
        )

    def learn(self, entries: list[dict[str, Any]]) -> None:
        self._remote = {
            str(entry.get("name", "")).lower(): self.is_marked(entry)
            for entry in entries
        }
        self._read_at = time.monotonic()

    def knows(self, model: str) -> bool:
        """False: read the list of the server first."""
        fresh = time.monotonic() - self._read_at < self.KEEP_S
        return self.by_name(model) or (fresh and self._full(model) in self._remote)

    def holds(self, model: str) -> bool:
        return self.by_name(model) or self._remote.get(self._full(model), False)

    @staticmethod
    def _full(model: str) -> str:
        name = model.lower()
        return name if ":" in name.rpartition("/")[2] else f"{name}:latest"
