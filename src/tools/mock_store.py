"""SQLite-backed store accessor for TeamFlow domain records."""

from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Optional

from src.db.database import TeamFlowDB, get_db


class MockStore:
    """Thread-safe accessor for the TeamFlow SQLite database."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self._custom_db: Optional[TeamFlowDB] = None
        if db_path is not None:
            path = Path(db_path)
            if path.suffix.lower() == ".json":
                self._custom_db = TeamFlowDB(
                    db_path=path.with_suffix(".db"),
                    mock_db_path=path,
                )
            else:
                self._custom_db = TeamFlowDB(db_path=path)

    @property
    def _db(self) -> TeamFlowDB:
        return self._custom_db if self._custom_db is not None else get_db()

    def reload(self) -> None:
        """Reseed the SQLite store from the configured JSON seed files."""
        self._db.initialize(force_reseed=True)

    def get_record(self, table: str, key: str) -> Optional[Dict[str, Any]]:
        """Return a deep copy of a record from SQLite so callers cannot mutate shared state."""
        record = self._db.get_record(table, key)
        return deepcopy(record) if record is not None else None


mock_store = MockStore()
