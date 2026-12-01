"""Read-only loader for data/mock_db.json."""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Optional

from src.config import DEFAULT_MOCK_DB_PATH


class MockStore:
    """Thread-safe, read-only accessor for the simulated e-commerce database."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self._db_path = Path(db_path) if db_path else DEFAULT_MOCK_DB_PATH
        self._cache: Optional[Dict[str, Any]] = None

    def _load(self) -> Dict[str, Any]:
        if self._cache is None:
            if not self._db_path.exists():
                raise FileNotFoundError(f"Mock database not found at {self._db_path}")
            with self._db_path.open("r", encoding="utf-8") as f:
                self._cache = json.load(f)
        return self._cache

    def reload(self) -> None:
        """Clear cache and reload from disk."""
        self._cache = None
        self._load()

    def get_record(self, table: str, key: str) -> Optional[Dict[str, Any]]:
        """Return a deep copy of a record so callers cannot mutate shared state."""
        data = self._load()
        record = data.get(table, {}).get(key)
        return deepcopy(record) if record is not None else None


mock_store = MockStore()