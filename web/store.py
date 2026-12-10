"""Small JSON-file persistence used by the web manager.

Every write goes to a temporary file that then replaces the target, so a crash
never leaves a half-written JSON behind. A lock serialises read-modify-write
cycles within the process.
"""
import copy
import json
import os
import tempfile
import threading
from pathlib import Path


class JsonFile:
    def __init__(self, path, default, private=False):
        self.path = Path(path)
        self.default = default
        self.private = private  # chmod 600 where the OS supports it (settings with keys)
        self._lock = threading.RLock()

    def read(self):
        with self._lock:
            if not self.path.exists():
                return copy.deepcopy(self.default)
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise ValueError(f"arquivo JSON corrompido ({self.path.name}): {exc}") from None

    def write(self, data):
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=self.path.name + ".", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            if self.private:
                try:
                    os.chmod(tmp, 0o600)
                except OSError:
                    pass
            os.replace(tmp, self.path)

    def update(self, mutate):
        """Read, let ``mutate(data)`` change it (may return a value), then write."""
        with self._lock:
            data = self.read()
            result = mutate(data)
            self.write(data)
            return result
