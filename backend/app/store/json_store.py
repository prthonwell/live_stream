"""JSON 文件原子读写与进程内全局锁。"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

_lock = threading.Lock()


class JsonStore:
    def __init__(self, path: Path, default: dict[str, Any]):
        self.path = path
        self.default = default
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write(default)

    def read(self) -> dict[str, Any]:
        with _lock:
            return self._read_unlocked()

    def write(self, data: dict[str, Any]) -> None:
        with _lock:
            self._write(data)

    def mutate(self, mutator: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
        """Read-modify-write under one lock to avoid lost updates."""
        with _lock:
            data = self._read_unlocked()
            mutator(data)
            self._write(data)
            return data

    def _read_unlocked(self) -> dict[str, Any]:
        with self.path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data: dict[str, Any]) -> None:
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        tmp.replace(self.path)
