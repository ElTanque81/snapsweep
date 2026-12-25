"""Remember every photo already checked, keyed by its content hash.

Re-scanning an album only analyses new or changed photos, duplicates are free,
and an interrupted scan picks up where it stopped. The cache holds verdicts and
masked findings only, never the model's raw reading of the image.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from pathlib import Path

PIPELINE_VERSION = "2"   # bump when prompts or checks change, so old verdicts are not reused


def file_hash(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ResultCache:
    def __init__(self, db: Path, backend_id: str):
        db.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db, check_same_thread=False)
        self.conn.execute("CREATE TABLE IF NOT EXISTS results (key TEXT PRIMARY KEY, data TEXT)")
        self.lock = threading.Lock()
        self.scope = f"{backend_id}|v{PIPELINE_VERSION}"

    def _key(self, digest: str) -> str:
        return f"{self.scope}|{digest}"

    def get(self, digest: str) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT data FROM results WHERE key=?", (self._key(digest),)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, digest: str, result: dict) -> None:
        keep = {k: v for k, v in result.items() if k not in ("file", "calls")}
        keep["calls"] = [{"prompt": c["prompt"], "seconds": c["seconds"]} for c in result.get("calls", [])]
        with self.lock:
            self.conn.execute("INSERT OR REPLACE INTO results VALUES (?, ?)", (self._key(digest), json.dumps(keep)))
            self.conn.commit()
