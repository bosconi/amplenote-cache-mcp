"""
Note-related tools for Amplenote MCP Server.
"""
import logging

from .database import DatabaseConnection
from .models import Note, NoteBasic, NoteReference, NoteReferences, NoteSearchResult, NoteWithTimestamp


logger = logging.getLogger(__name__)

NOTE_COLUMNS = "remote_uuid, local_uuid, name, metadata, text, remote_content, remote_digest"
NOTE_SELECT = f"SELECT {NOTE_COLUMNS} FROM notes"


def _row_to_note(row: tuple) -> Note:
    return {
        "remote_uuid": row[0],
        "local_uuid": row[1],
        "name": row[2],
        "metadata": row[3],
        "text": row[4],
        "remote_content": row[5],
        "remote_digest": row[6]
    }


def _row_to_note_basic(row: tuple) -> NoteBasic:
    return {
        "remote_uuid": row[0],
        "local_uuid": row[1],
        "name": row[2]
    }


def _row_to_note_reference(row: tuple) -> NoteReference:
    return {
        "uuid": row[0],
        "name": row[1]
    }


class NotesService:
    def __init__(self, db_connection: DatabaseConnection):
        self.db_connection = db_connection

    def search_notes(self, query: str, limit: int = 10, offset: int = 0) -> list[NoteSearchResult]:
        with self.db_connection.readonly_cursor() as cursor:
            cursor.execute("""
                SELECT n.remote_uuid, n.name, snippet(notes_search_index, '[', ']', '...', -1, 32) as snippet
                FROM notes_search_index
                JOIN notes n ON notes_search_index.docid = n.rowid
                WHERE notes_search_index MATCH ?
                LIMIT ? OFFSET ?
            """, (query, limit, offset))

            return [
                {"uuid": row[0], "name": row[1], "snippet": row[2]}
                for row in cursor.fetchall()
            ]

    def get_note_by_uuid(self, uuid: str) -> Note | None:
        with self.db_connection.readonly_cursor() as cursor:
            cursor.execute(f"""
                {NOTE_SELECT}
                WHERE remote_uuid = ? OR local_uuid = ?
            """, (uuid, uuid))

            row = cursor.fetchone()
            if not row:
                logger.info("Note with UUID %s not found", uuid)
                return None

            return _row_to_note(row)

    def get_note_by_name(self, name: str) -> Note | None:
        with self.db_connection.readonly_cursor() as cursor:
            cursor.execute(f"""
                {NOTE_SELECT}
                WHERE name LIKE ?
                LIMIT 1
            """, (f"%{name}%",))

            row = cursor.fetchone()
            if not row:
                logger.info("Note with name containing %s not found", name)
                return None

            return _row_to_note(row)

    def list_notes(self, limit: int = 20, offset: int = 0) -> list[NoteBasic]:
        """List all notes with pagination ordered by last change."""
        with self.db_connection.readonly_cursor() as cursor:
            cursor.execute("""
                SELECT remote_uuid, local_uuid, name
                FROM notes
                ORDER BY name
                LIMIT ? OFFSET ?
            """, (limit, offset))

            return [_row_to_note_basic(row) for row in cursor.fetchall()]

    def get_note_references(self, reference_note_uuid: str) -> NoteReferences:
        with self.db_connection.readonly_cursor() as cursor:
            cursor.execute("""
                SELECT nr.local_uuid, n.name
                FROM note_references nr
                LEFT JOIN notes n ON nr.local_uuid = n.local_uuid
                WHERE nr.referenced_uuid = ?
            """, (reference_note_uuid,))

            referenced_by = [_row_to_note_reference(row) for row in cursor.fetchall()]

            cursor.execute("""
                SELECT nr.referenced_uuid, n.name
                FROM note_references nr
                LEFT JOIN notes n ON nr.referenced_uuid = n.local_uuid
                WHERE nr.local_uuid = ?
            """, (reference_note_uuid,))

            references = [_row_to_note_reference(row) for row in cursor.fetchall()]

            return {
                "referenced_by": referenced_by,
                "references": references
            }
