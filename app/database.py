import logging
import sqlite3

from .config import Settings


logger = logging.getLogger(__name__)


class DatabaseConnection:
    def __init__(self, settings: Settings):
        self.settings = settings

    def get_readonly_connection(self) -> sqlite3.Connection:
        db_path = self.settings.db_path.expanduser()
        if not db_path.exists():
            logger.error("Amplenote database not found at configured path")
            raise FileNotFoundError(
                "Amplenote database not found. Check AMPLENOTE_DB_PATH configuration."
            )

        # Open database in read-only mode using URI syntax
        return sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)

